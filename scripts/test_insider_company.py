import unittest
from datetime import date
from insider_company import summarize
from test_insider_patterns import record

class TestCompany(unittest.TestCase):
    def test_windows(self):
        records=[record("2026-12-08"),record("2026-12-14"),record("2026-11-25",owner="2",plan="false"),record("2026-12-15",owner="3"),record("2026-12-07",owner="4",form="4/A")]
        result={ (r["window_days"],r["code"]):r for r in summarize(records,date(2026,12,14))}
        self.assertEqual(result[7,"S"]["rows"],2)
        self.assertEqual(result[7,"S"]["distinct_owners"],1)
        self.assertEqual(result[30,"S"]["distinct_owners"],2)
        self.assertTrue(result[30,"S"]["multiple_owners"])
        self.assertEqual(result[30,"S"]["plans"]["not_reported"]["rows"],1)
        self.assertEqual(result[30,"S"]["priced_rows"],0)
        self.assertEqual(result[90,"P"]["rows"],0)
    def test_value(self):
        d,r=record("2026-12-14")
        r["reported_value_estimate"]="125.50"
        result=summarize([(d,r)],date(2026,12,14))
        self.assertEqual(result[1]["value_estimate"],"125.50")
        self.assertEqual(result[1]["priced_rows"],1)

if __name__=="__main__":
    unittest.main()
