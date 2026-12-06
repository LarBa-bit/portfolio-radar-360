import unittest
from datetime import date,timedelta
from short_series import build

class SeriesTests(unittest.TestCase):
    today=date(2026,12,6)
    def row(self,age=0,**kw):
        return dict(source="fixture",isin="DE0007164600",company="Example",holder="Fund A",url="https://example.invalid/1",position_date=(self.today-timedelta(days=age)).isoformat(),status="public",percent="0.80") | kw
    def one(self,*rows): return build(rows,self.today,7)[0]
    def test_empty(self): self.assertEqual(build([],self.today),[])
    def test_window(self): self.assertEqual(len(self.one(self.row())["total"]),8)
    def test_missing(self): self.assertIsNone(self.one(self.row())["total"][0]["value"])
    def test_anchor(self): self.assertEqual(self.one(self.row(20))["total"][0]["value"],"0.80")
    def test_step(self): self.assertEqual(self.one(self.row(8),self.row(2,percent="1.20"))["total"][-1]["value"],"1.20")
    def test_below(self): self.assertIsNone(self.one(self.row(8),self.row(status="below_threshold",percent=None))["total"][-1]["value"])
    def test_conflict(self): self.assertIsNone(self.one(self.row(),self.row(percent="1.20"))["total"][-1]["value"])
    def test_alias(self): self.assertIsNone(self.one(self.row(),self.row(holder=" FUND A "))["total"][-1]["value"])
    def test_sum(self): self.assertEqual(self.one(self.row(),self.row(holder="B"))["total"][-1]["value"],"1.60")
    def test_partial(self): self.assertIsNone(self.one(self.row(8),self.row(holder="B"))["total"][0]["value"])
    def test_sources(self): self.assertEqual(len(build([self.row(),self.row(source="other")],self.today)),2)
    def test_isin(self): self.assertEqual(len(build([self.row(),self.row(isin="DE000BASF111")],self.today)),2)
    def test_report_date(self): self.assertEqual(self.one(self.row(8))["holders"][0]["points"][-1]["report_date"],self.row(8)["position_date"])
    def test_excess(self): self.assertIsNone(self.one(self.row(percent="60"),self.row(holder="B",percent="60"))["total"][-1]["value"])

if __name__=="__main__": unittest.main()
