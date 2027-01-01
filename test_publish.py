import json
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree
from publish import read, changed, delta, chart, PANEL, ROOT, SITE, HEADER
from research import SECTORS, SECTOR, roster


class Publication(unittest.TestCase):
    def test_sectors(self):
        self.assertEqual(len(PANEL),100)
        self.assertEqual(len(set(PANEL.values())),100)
        self.assertEqual(len(SECTORS),11)
        self.assertTrue(all(list(SECTOR.values()).count(s)>=5 for s in SECTORS))
        self.assertTrue(set('AAPL MSFT NVDA AMZN GOOGL TSLA NFLX WMT AVGO CMG'.split()).issubset(PANEL))
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'bad.csv'
            path.write_text(Path('companies.csv').read_text().replace('0000320193','0000789019'))
            with self.assertRaises(ValueError):
                roster(path)

    def test_public_panel(self):
        rows = read(ROOT/'panel.csv')
        self.assertEqual(set(PANEL), {r[0] for r in rows})
        self.assertEqual(list(filter(changed, rows)), read(ROOT/'comparisons.csv'))
        self.assertTrue(any(not changed(r) for r in rows))
        self.assertEqual(len(ElementTree.fromstring(chart(rows)).findall('.//{*}rect')), len(rows)+1)

    def test_reject_tampering(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'test.csv'
            good = (ROOT/'panel.csv').read_text()
            for bad in (good.replace('www.sec.gov', 'example.org', 1), good + good.splitlines()[1] + '\n'):
                path.write_text(bad)
                with self.assertRaises(ValueError):
                    read(path)

    def test_weekly_delta(self):
        rows = read(ROOT/'panel.csv')
        updated = rows[1][:-1] + ['new']
        self.assertIn('1 added · 1 updated · 1 removed', delta([updated, rows[2]], rows[:2]))
        self.assertIn('0 added · 0 updated · 0 removed', delta(rows, rows))

    @unittest.skipUnless((SITE/'index.html').exists(), 'Site checked after rendering')
    def test_render(self):
        page = (SITE/'index.html').read_text(encoding='utf-8')
        rows = read(ROOT/'panel.csv')
        self.assertEqual(json.loads((SITE/'panel.json').read_text()), [dict(zip(HEADER, r)) for r in rows])
        self.assertEqual(page.count('<tr><th scope="row">'), sum(map(changed, rows)))
        self.assertNotIn('@@', page)
        self.assertEqual(page.count('<details class="group">'),11)
        self.assertTrue(all(f'<summary>{s} · ' in page for s in SECTORS))
        names = {ticker.lower()+'.html' for ticker in PANEL}
        urls = ElementTree.parse(SITE/'sitemap.xml').findall('.//{*}loc')
        self.assertEqual([u.text.rsplit('/',1)[-1] for u in urls], [''])
        web=json.loads((ROOT/'web.json').read_text())
        self.assertEqual(set(web['companies']),set(PANEL))
        for symbol,company in web['companies'].items():
            self.assertEqual(sorted(company['rows']),sorted([r[i] for i in (2,3,4,5,6,8,9,10)] for r in rows if r[0]==symbol))
        for name in names:
            self.assertIn(f'href="{name}"', page)
            html = (SITE/name).read_text(encoding='utf-8')
            self.assertIn('#the-proposed-report', html)
            self.assertIn('https://huggingface.co/datasets/Paperpe/paperpe-verify-annual-eps', html)
            self.assertIn('https://www.kaggle.com/datasets/paperpe/paperpe-verify-annual-eps', html)
            self.assertIn('rel="canonical"', html)
            self.assertIn(SECTOR[name[:-5].upper()], html)
        self.assertEqual({p.name for p in SITE.iterdir()}, names | {'panel.json','panel.csv','comparisons.csv','chart.svg','social.png','sitemap.xml','index.html'})
