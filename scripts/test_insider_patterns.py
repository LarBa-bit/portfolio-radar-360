import unittest
from insider_patterns import patterns

def record(day,shares="10",owner="1",plan="true",form="4"):
    return ({"form":form,"issuer_cik":"123","owners":[{"cik":owner,"name":"Example"}],"rule_10b5_1":plan},{"table":"nonDerivativeTable","ownership":"D","security":"Common Stock","code":"S","direction":"D","shares":shares,"shares_after":"100","date":day})

class TestPatterns(unittest.TestCase):
    def test_regular(self):
        r=patterns([record("2026-11-17"),record("2026-11-24"),record("2026-12-01")])[0]
        self.assertTrue(r["regular_equal_quantity"])
        self.assertEqual(r["interval_days"],[7,7])
        self.assertFalse(r["cluster_within_3_days"])
    def test_cluster(self):
        r=patterns([record("2026-11-25",plan="false"),record("2026-11-27",plan=None)])[0]
        self.assertTrue(r["cluster_within_3_days"])
        self.assertFalse(r["regular_equal_quantity"])
        self.assertEqual(r["plan_rows"],{"not_reported":1,"unknown":1})
    def test_separation(self):
        r=patterns([record("2026-11-25"),record("2026-11-25"),record("2026-11-27",owner="2"),record("2026-11-28",form="4/A")])
        self.assertEqual(len(r),2)
        self.assertEqual(r[0]["distinct_days"],1)
        self.assertFalse(r[0]["cluster_within_3_days"])

if __name__=="__main__":
    unittest.main()
