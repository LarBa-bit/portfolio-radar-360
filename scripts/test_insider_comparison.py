import unittest
from datetime import date,timedelta
from decimal import Decimal
from insider_comparison import compare
from test_insider_patterns import record

class TestComparison(unittest.TestCase):
    def test_windows(self):
        now=date(2026,12,14)
        rows=[record((now-timedelta(days=n)).isoformat()) for n in (0,29,30,359,360,-1)]
        r=next(r for r in compare(rows,now) if r["owner_cik"] is None and r["plan"]=="all")
        self.assertEqual(r["current"]["rows"],2)
        self.assertEqual(r["baseline_mean"]["rows"],Decimal(2)/11)
        self.assertEqual(r["active_baseline_windows"],2)
        self.assertEqual(r["ratio"]["rows"],Decimal(2)/(Decimal(2)/11))
        self.assertIsNone(r["current"]["value"])
        self.assertIsNone(r["baseline_mean"]["value"])
    def test_zero_and_plan(self):
        rows=[record("2026-12-14",plan="false"),record("2026-12-14",owner="2",plan="true")]
        results=compare(rows,date(2026,12,14))
        r=next(r for r in results if r["owner_cik"] is None and r["plan"]=="all")
        self.assertEqual(r["current"]["owners"],2)
        self.assertIsNone(r["ratio"]["shares"])
        self.assertEqual(len(results),7)

if __name__=="__main__":
    unittest.main()
