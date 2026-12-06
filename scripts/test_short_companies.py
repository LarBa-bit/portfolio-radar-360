import unittest
from short_companies import summarize

class CompanyTests(unittest.TestCase):
    def row(self,**kw):
        return dict(source="fixture",isin="DE0007164600",company="Example AG",holder="Fund A",percent="0.80",status="public",change="increased",age_days=1) | kw
    def one(self,*rows): return summarize(rows)[0]
    def test_empty(self): self.assertEqual(summarize([]),[])
    def test_sum(self): self.assertEqual(self.one(self.row(),self.row(holder="Fund B",percent="1.20"))["reported_sum_percent"],"2.00")
    def test_counts(self):
        x=self.one(self.row(),self.row(holder="Fund B",change="decreased"))
        self.assertEqual((x["public_holders"],x["increased"],x["decreased"]),(2,1,1))
    def test_sources(self): self.assertEqual(len(summarize([self.row(),self.row(source="other")])),2)
    def test_isin(self): self.assertEqual(len(summarize([self.row(),self.row(isin="DE000BASF111")])),2)
    def test_conflict(self): self.assertIsNone(self.one(self.row(change="conflicting_reports"))["reported_sum_percent"])
    def test_alias(self): self.assertEqual(self.one(self.row(),self.row(holder=" FUND  A "))["excluded_conflicts"],1)
    def test_below(self): self.assertIsNone(self.one(self.row(status="below_threshold",percent=None))["reported_sum_percent"])
    def test_stale(self): self.assertEqual(self.one(self.row(age_days=31))["stale_holders"],1)
    def test_boundary(self): self.assertEqual(self.one(self.row(age_days=30))["stale_holders"],0)
    def test_stale_included(self): self.assertEqual(self.one(self.row(age_days=100))["reported_sum_percent"],"0.80")
    def test_impossible_sum(self): self.assertTrue(self.one(self.row(percent="60"),self.row(holder="B",percent="60"))["sum_exceeds_100"])
    def test_names(self): self.assertEqual(len(self.one(self.row(),self.row(holder="B",company="Other name"))["company_names"]),2)
    def test_order(self): self.assertEqual(self.one(self.row(),self.row(holder="B",percent="2.00"))["positions"][0]["holder"],"B")

if __name__=="__main__": unittest.main()
