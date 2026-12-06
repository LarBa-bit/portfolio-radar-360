import unittest
from datetime import date,timedelta
from short_history import merge

class HistoryTests(unittest.TestCase):
    today=date(2026,12,6)
    def row(self,age=0,**kw):
        return dict(source="fixture",holder="Fund",company="Example",isin="DE0007164600",url="https://example.invalid/1",position_date=(self.today-timedelta(days=age)).isoformat(),status="public",percent="0.60") | kw
    def run_merge(self,current,previous=()):
        return merge(list(current),list(previous),self.today)
    def test_empty(self): self.assertEqual(self.run_merge([])[0],[])
    def test_outage(self): self.assertEqual(len(self.run_merge([], [self.row()])[0]),1)
    def test_anchor(self): self.assertEqual(len(self.run_merge([self.row(150),self.row(100),self.row(10)])[0]),2)
    def test_old_latest(self): self.assertEqual(self.run_merge([self.row(150)])[1][0]["age_days"],150)
    def test_duplicate(self): self.assertEqual(self.run_merge([self.row()],[self.row(percent="0.600")])[2]["exact_duplicates"],1)
    def test_delta7(self): self.assertEqual(self.run_merge([self.row(8),self.row(percent="0.80")])[1][0]["delta_7d_pp"],"0.20")
    def test_delta30(self): self.assertEqual(self.run_merge([self.row(31),self.row(percent="0.90")])[1][0]["delta_30d_pp"],"0.30")
    def test_missing(self): self.assertIsNone(self.run_merge([self.row()])[1][0]["delta_7d_pp"])
    def test_below(self): self.assertIsNone(self.run_merge([self.row(8),self.row(3,status="below_threshold",percent=None),self.row()])[1][0]["delta_7d_pp"])
    def test_conflict(self): self.assertIsNone(self.run_merge([self.row(8),self.row(),self.row(percent="0.80")])[1][0]["delta_7d_pp"])
    def test_conflict_retained(self): self.assertEqual(len(self.run_merge([self.row(),self.row(percent="0.80")])[0]),2)
    def test_invalid(self): self.assertEqual(self.run_merge([None,self.row(percent="NaN")])[2]["invalid_rows"],2)
    def test_separate_sources(self): self.assertEqual(len(self.run_merge([self.row(),self.row(source="other")])[1]),2)
    def test_stale_baseline(self): self.assertEqual(self.run_merge([self.row(100)])[1][0]["baseline_30d_date"],self.row(100)["position_date"])

if __name__=="__main__": unittest.main()
