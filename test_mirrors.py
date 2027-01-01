"""Network-free checks for isolated packaging and non-duplicating publication."""
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.error import URLError

import mirrors as m


class MirrorTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.ref = m.ref_for('owner')

    def test_packages(self):
        for target, card in [('kaggle', 'dataset-metadata.json'), ('huggingface', 'README.md')]:
            path = self.folder / target
            path.mkdir()
            data = m.package(target, 'owner', path)
            self.assertEqual({p.name for p in path.iterdir()}, {*data, card})
            for name in m.FILES:
                self.assertEqual(m.read(path / name), m.read(m.ROOT / name))
                self.assertEqual((path / name).read_bytes(), data[name])
            text = (path / card).read_text(encoding='utf-8')
            self.assertIn('www.sec.gov', text)
            self.assertNotIn('docs.google.com', text)
            if target == 'kaggle':
                obj = json.loads(text)
                self.assertEqual(obj['id'], self.ref)
                self.assertLessEqual(len(obj['title']), 50)
                self.assertTrue(20 <= len(obj['subtitle']) <= 80)
            with self.assertRaises(ValueError):
                m.package(target, 'owner', path)

    def test_fail_closed(self):
        for bad in ('', 'user/repo', '..', 'https://example.com'):
            with self.assertRaises(ValueError):
                m.ref_for(bad)
        with patch.object(m, 'read', return_value=[]), self.assertRaises(ValueError):
            m.package('kaggle', 'owner', self.folder)

    def test_public_checks(self):
        data = m.package('kaggle', 'owner', self.folder)
        with patch.object(m, 'kaggle_matches', side_effect=[URLError('indexing'), True]), \
                patch.object(m.time, 'sleep') as wait:
            m.verify('kaggle', self.ref, data)
            wait.assert_called_once()
        with patch.object(m, 'hub_matches', return_value=False), patch.object(m.time, 'sleep'), \
                self.assertRaises(RuntimeError):
            m.verify('huggingface', self.ref, data)

    def test_metadata_only(self):
        data = m.package('kaggle','paperpe', self.folder)
        listing = dict(currentVersionNumber=2,totalBytes=sum(map(len,data.values())),
                       versions=[dict(versionNumber=2,status='Ready',versionNotes=m.version_note(data))])
        files=[dict(name=k, totalBytes=len(v)) for k,v in data.items()]
        def read(req, **kwargs):
            self.assertEqual(req.full_url, 'https://api.kaggle.com/v1/datasets/list/'+m.kaggle_card.REF)
            return io.BytesIO(json.dumps(dict(datasetFiles=files)).encode())
        with patch.object(m.kaggle_card,'read_listing',return_value=listing), patch.object(m,'urlopen',side_effect=read):
            self.assertTrue(m.kaggle_matches(m.kaggle_card.REF,data))
            files[0]['totalBytes']+=1
            self.assertFalse(m.kaggle_matches(m.kaggle_card.REF,data))
        for name in m.FILES:
            self.assertNotEqual(m.version_note(data), m.version_note({**data,name:b'x'+data[name][1:]}))
        self.assertFalse(hasattr(m,'download'))

    def test_skip_unchanged_kaggle(self):
        api = Mock()
        api.dataset_status.return_value = 'ready'
        api.dataset_list_files.return_value = SimpleNamespace(
            files=[SimpleNamespace(name=f) for f in m.FILES], next_page_token='', error_message='')
        data = m.package('kaggle', 'paperpe', self.folder)
        modules = {'kaggle': SimpleNamespace(api=api)}
        target = json.loads((self.folder/'dataset-metadata.json').read_text(encoding='utf-8'))
        target.update(currentVersionNumber=2, versions=[dict(versionNumber=2,versionNotes=m.version_note(data))])
        with patch.dict(sys.modules, modules), patch.object(m, 'kaggle_matches', return_value=True), \
                patch.object(m.kaggle_card, 'read_public', return_value=target), \
                patch.object(m.kaggle_card, 'read_listing', return_value=target):
            m.kaggle(m.kaggle_card.REF, self.folder, data)
            with self.assertRaises(ValueError):
                m.kaggle(self.ref, self.folder, data)
        api.dataset_metadata_update.assert_not_called()
        api.dataset_create_new.assert_not_called()
        api.dataset_create_version.assert_not_called()

    def test_kaggle_version_ahead_of_default_download(self):
        api = Mock()
        api.dataset_status.return_value = 'ready'
        api.dataset_list_files.return_value = SimpleNamespace(
            files=[SimpleNamespace(name=f) for f in m.FILES], next_page_token='', error_message='')
        data = m.package('kaggle', 'paperpe', self.folder)
        version = dict(versionNumber=2, versionNotesNullable=m.version_note(data))
        listing = dict(versions=[version], currentVersionNumber=1)
        with patch.dict(sys.modules, {'kaggle': SimpleNamespace(api=api)}), \
                patch.object(m, 'verify') as verify, \
                patch.object(m.kaggle_card, 'read_public'), patch.object(m.kaggle_card, 'sync') as sync, \
                patch.object(m.kaggle_card, 'read_listing', return_value=listing):
            m.kaggle(m.kaggle_card.REF, self.folder, data)
            verify.assert_called_once_with('kaggle', m.kaggle_card.REF, data)
            sync.assert_called_once()
            version['versionNotesNullable'] = 'another update'
            with self.assertRaises(RuntimeError):
                m.kaggle(m.kaggle_card.REF, self.folder, data)
        api.dataset_create_version.assert_not_called()

    def test_skip_unchanged_hub(self):
        api = Mock()
        api.whoami.return_value = {'name': 'owner'}
        api.dataset_info.return_value = SimpleNamespace(
            private=False, siblings=[SimpleNamespace(rfilename=n) for n in [*m.FILES, 'README.md']])
        data = m.package('huggingface', 'owner', self.folder)
        modules = {'huggingface_hub': SimpleNamespace(HfApi=lambda **kw: api)}
        with patch.dict(sys.modules, modules), patch.dict(os.environ, HF_TOKEN='offline'), \
                patch.object(m, 'hub_matches', return_value=True):
            m.huggingface(self.ref, self.folder)
        api.create_repo.assert_not_called()
        api.upload_folder.assert_not_called()

    def test_kaggle_example_and_metadata(self):
        m.package('kaggle','paperpe',self.folder)
        wanted = json.loads((self.folder/'dataset-metadata.json').read_text(encoding='utf-8'))
        self.assertIn(m.REPO+'#check-your-backtest',wanted['description'])
        self.assertNotIn('US$19',wanted['description'])
        self.assertEqual(len(wanted['resources']),2)
        for item in wanted['resources']:
            self.assertEqual([x['name'] for x in item['schema']['fields']],m.HEADER)
        directory = self.folder/m.SLUG
        directory.mkdir()
        (directory/'panel.csv').write_bytes((self.folder/'panel.csv').read_bytes())
        example = wanted['description'].split('```python')[1].split('```')[0]
        log = Mock()
        exec(example.replace('"/kaggle/input"',repr(str(self.folder))), {'print':log})
        self.assertEqual(log.call_args_list[0].args, tuple(len(m.read(m.ROOT/n)) for n in reversed(m.FILES)))
        api = Mock()
        api.dataset_metadata.return_value = self.folder/'dataset-metadata.json'
        with patch.object(m.kaggle_card, 'read_public',return_value=wanted), \
                patch.object(m.kaggle_card, 'read_listing',side_effect=[{},wanted]):
            m.kaggle_card.sync(api,self.folder,dict(wanted,keywords=[]))
        with patch.object(m.kaggle_card, 'read_listing',return_value=wanted):
            m.kaggle_card.sync(api,self.folder,{})
        api.dataset_metadata_update.assert_called_once()
        api.dataset_create_version.assert_not_called()
        (self.folder/'dataset-metadata.json').write_text(json.dumps(dict(wanted,collaborators=[{}])))
        with patch.object(m.kaggle_card, 'read_listing',return_value={}), self.assertRaises(ValueError):
            m.kaggle_card.sync(api,self.folder,{})
        api.dataset_metadata_update.assert_called_once()

    def test_public_tree(self):
        tree = json.dumps([{'path':'README.md','oid':'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391'}]).encode()
        for content, expected in [(b'', True), (b'changed', False)]:
            with patch.object(m, 'urlopen', return_value=io.BytesIO(tree)):
                self.assertEqual(m.hub_matches(self.ref, {'README.md':content}), expected)

    def test_hub_discovery(self):
        data = m.package('huggingface', 'Paperpe', self.folder)
        for name in ('panel','comparisons'):
            records = [json.loads(line) for line in data[name+'.jsonl'].splitlines()]
            rows = m.read(m.ROOT/(name+'.csv'))
            self.assertEqual(len(records), len(rows))
            for record, row in zip(records, rows):
                self.assertEqual(list(record), m.HEADER)
                self.assertEqual(len(record['cik']), 10)
                for k, v in zip(m.HEADER, row):
                    self.assertEqual(record[k], float(v) if k.endswith('_usd_per_share') else v)
        card = (self.folder/'README.md').read_text(encoding='utf-8')
        self.assertEqual(card.count('name: cik\n    dtype: string'), 2)
        self.assertIn('load_dataset("Paperpe/'+m.SLUG+'"', card)
        self.assertIn(m.REPO+'#check-your-backtest', card)
        self.assertIn('0000320193', card)
        self.assertNotIn('US$19', card)
        readme = Path('README.md').read_text(encoding='utf-8')
        self.assertIn('## Check your backtest', readme)
        self.assertIn('US$19', readme)
        snippet = compile(card.split('```python')[1].split('```')[0], '<example>', 'exec')
        class Rows(list):
            def filter(self, check):
                return Rows(filter(check, self))
        panel = Rows(json.loads(line) for line in data['panel.jsonl'].splitlines())
        for suffix in ('', ' 00:00:00'):
            sample = Rows(dict(row, end=row['end']+suffix) for row in panel)
            library = SimpleNamespace(load_dataset=lambda *args, **kw: sample)
            log = Mock()
            with patch.dict(sys.modules, datasets=library):
                exec(snippet, {'print':log})
            self.assertEqual(log.call_count, 2)
            self.assertIn('2018-11-05', log.call_args.args)

    def test_missing_repo_never_created(self):
        api = Mock()
        api.whoami.return_value = {'name':'owner'}
        api.repo_exists.return_value = False
        modules = {'huggingface_hub': SimpleNamespace(HfApi=lambda **kw: api)}
        with patch.dict(sys.modules, modules), patch.dict(os.environ, HF_TOKEN='offline'), self.assertRaises(ValueError):
            m.huggingface(self.ref, self.folder)
        api.create_repo.assert_not_called()
        api.upload_folder.assert_not_called()
