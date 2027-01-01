import csv
import tempfile
import unittest
from pathlib import Path

from issuers import BASE, NOTES, REPO, build, money, render
from research import PANEL


class IssuerPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with Path('research/panel.csv').open(encoding='utf-8', newline='') as f:
            cls.panel = list(csv.reader(f))[1:]

    def test_all_issuers(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp)
            build(site, self.panel, '2026-12-31')
            self.assertEqual({p.stem for p in site.glob('*.html')}, {s.lower() for s in PANEL})
            for symbol in PANEL:
                filename = f'{symbol.lower()}.html'
                page = (site / filename).read_text(encoding='utf-8')
                self.assertIn(f'rel="canonical" href="https://paperpe.in/verify/{symbol.lower()}"', page)
                self.assertIn(f'href="{REPO}#the-proposed-report"', page)
                self.assertIn('href="./"', page)
                self.assertIn(f'utm_source=issuer&amp;utm_campaign=verify19&amp;utm_medium={symbol}', page)
                self.assertIn('Using '+symbol+' in a backtest?', page)
                rows = [r for r in self.panel if r[0] == symbol]
                self.assertEqual(page.count('<th scope="row">'), len(rows))
                for r in rows:
                    self.assertIn(f'{r[3]}<small>From {r[2]}', page)
                    for i in (5, 9):
                        self.assertIn(f'<strong>{money(r[i])}</strong>', page)
                        self.assertIn(f'href="{r[i+2]}"', page)

    def test_remove_note_if_data_changes(self):
        r = next(r.copy() for r in self.panel if r[0] == 'MSFT')
        r[3], r[5], r[9] = NOTES['MSFT'][1:4]
        self.assertIn(NOTES['MSFT'][4], render('MSFT', [r], '2026-12-31'))
        r[9] = '1.01'
        self.assertNotIn(NOTES['MSFT'][4], render('MSFT', [r], '2026-12-31'))

    def test_money(self):
        self.assertEqual(money('-1.2'), '−$1.20')
        self.assertEqual(money('2.9775'), '$2.9775')
        self.assertEqual(money('0'), '$0.00')
