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

    def test_subseries(self):
        rows=[record("2026-10-01","50"),record("2026-11-17"),record("2026-11-24","10.4"),record("2026-12-02"),record("2026-12-09"),record("2026-12-10","50")]
        r=patterns(rows)[0]
        self.assertFalse(r["regular_equal_quantity"])
        self.assertEqual(len(r["regular_series"]),1)
        self.assertEqual(r["regular_series"][0]["dates"],["2026-11-17","2026-11-24","2026-12-02","2026-12-09"])
    def test_plan_separation(self):
        rows=[record("2026-11-17"),record("2026-11-24",plan="false"),record("2026-12-01")]
        self.assertEqual(patterns(rows)[0]["regular_series"],[])
    def test_pause(self):
        rows=[record(d) for d in ["2026-10-01","2026-10-08","2026-10-15","2026-11-01","2026-11-08","2026-11-15"]]
        self.assertEqual(len(patterns(rows)[0]["regular_series"]),2)
    def test_quantity_limit(self):
        rows=[record("2026-11-17"),record("2026-11-24","10.6"),record("2026-12-01")]
        self.assertEqual(patterns(rows)[0]["regular_series"],[])

if __name__=="__main__":
    unittest.main()
