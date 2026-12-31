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
            self.assertEqual({p.name for p in path.iterdir()}, {*m.FILES, card})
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
        with patch.object(m, 'download', side_effect=[URLError('indexing'), *data.values()]), \
                patch.object(m.time, 'sleep') as wait:
            m.verify('kaggle', self.ref, data)
            wait.assert_called_once()
        with patch.object(m, 'download', return_value=b'wrong'), patch.object(m.time, 'sleep'), \
                self.assertRaises(RuntimeError):
            m.verify('huggingface', self.ref, data)

    def test_skip_unchanged_kaggle(self):
        api = Mock()
        api.dataset_status.return_value = 'ready'
        api.dataset_list_files.return_value = SimpleNamespace(
            files=[SimpleNamespace(name=f) for f in m.FILES], next_page_token='', error_message='')
        data = m.package('kaggle', 'owner', self.folder)
        modules = {'kaggle': SimpleNamespace(api=api), 'requests.exceptions': SimpleNamespace(HTTPError=URLError)}
        with patch.dict(sys.modules, modules), patch.object(m, 'download', side_effect=list(data.values())):
            m.kaggle(self.ref, self.folder, data)
        api.dataset_create_new.assert_not_called()
        api.dataset_create_version.assert_not_called()

    def test_skip_unchanged_hub(self):
        api = Mock()
        api.whoami.return_value = {'name': 'owner'}
        api.dataset_info.return_value = SimpleNamespace(
            private=False, siblings=[SimpleNamespace(rfilename=n) for n in [*m.FILES, 'README.md']])
        data = m.package('huggingface', 'owner', self.folder)
        modules = {'huggingface_hub': SimpleNamespace(HfApi=lambda **kw: api)}
        with patch.dict(sys.modules, modules), patch.dict(os.environ, HF_TOKEN='offline'), \
                patch.object(m, 'download', side_effect=list(data.values())), \
                patch.object(m, 'urlopen', return_value=io.BytesIO((self.folder/'README.md').read_bytes())):
            m.huggingface(self.ref, self.folder)
        api.create_repo.assert_not_called()
        api.upload_folder.assert_not_called()
