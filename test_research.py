import unittest
from research import compare, observations


class FilingTests(unittest.TestCase):
    def run_pair(self, *extra):
        base = dict(start="2018-01-01", end="2018-12-31", filed="2019-02-01",
                    accn="0000000001-19-000001", form="10-K", val=4)
        later = dict(base, filed="2020-02-01", accn="0000000001-20-000002", val=1)
        records = [base, base, later] + [dict(base, **r) for r in extra]
        data = {"units": {"USD/shares": records}}
        source = {"cik": 1, "facts": {"us-gaap": {"EarningsPerShareDiluted": data}}}
        return compare("TEST", 1, observations(source, 1))

    def test_duplicates_and_exclusions(self):
        rows, n, excluded = self.run_pair(dict(form="10-Q", val=9), dict(start="2018-10-01", val=2))
        self.assertEqual((len(rows), n, excluded), (1, 1, 0))
        self.assertEqual((rows[0][5], rows[0][9]), ("4", "1"))

    def test_ambiguities(self):
        self.assertEqual(self.run_pair(dict(val=8)), ([], 0, 1))
        self.assertEqual(self.run_pair(dict(accn="0000000001-19-000002")), ([], 0, 1))

    def test_reversal(self):
        self.assertEqual(self.run_pair(dict(filed="2021-02-01", accn="0000000001-21-000003", form="10-K/A")), ([], 1, 0))

    def test_invalid_accession(self):
        with self.assertRaises(ValueError):
            self.run_pair(dict(accn="bad"))
