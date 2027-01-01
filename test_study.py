import json
import unittest
from unittest.mock import patch,Mock
from tempfile import TemporaryDirectory
from pathlib import Path
from contextlib import redirect_stdout
import io
import study_notebook as n
from publish import read, findings, ROOT

class Study(unittest.TestCase):
    def test_notebook(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp)
            items = n.write(p)
            settings=json.loads((p/'kernel-metadata.json').read_text())
            self.assertFalse(settings['enable_gpu'] or settings['enable_internet'] or settings['is_private'])
            self.assertEqual(settings['dataset_sources'],[n.DATA])
            state={}
            printed=io.StringIO()
            with redirect_stdout(printed):
                for cell in items:
                    if cell['cell_type']=='code':
                        exec(''.join(cell['source']).replace('/kaggle/input','research/.' ).replace("list(Path('research/.').rglob('panel.csv'))","[Path('research/panel.csv')]"),state)
            self.assertEqual(len(state['changed']),len(read(ROOT/'comparisons.csv')))
            self.assertIn('2.98%',printed.getvalue())
            self.assertIn('11.92%',printed.getvalue())
            self.assertIn('utm_source=notebook',''.join(items[-1]['source']))
    def test_skip_existing(self):
        api=Mock()
        api.kernels_list.return_value=[Mock(ref=n.REF)]
        with patch.object(n,'matches',return_value=True):
            n.sync(api)
        api.kernels_push.assert_not_called()
    def test_delta(self):
        panel=read(ROOT/'panel.csv')
        self.assertIn('No newly differing pairs',findings(panel,panel))
        self.assertIn('utm_source=weekly',findings(panel,[]))
