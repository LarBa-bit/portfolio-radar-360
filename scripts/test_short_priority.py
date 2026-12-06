import unittest
from datetime import date
from short_priority import assess

class PriorityTests(unittest.TestCase):
    today=date(2026,12,6)
    def p(self,holder="A",**kw):
        return dict(holder=holder,position_date="2026-12-06",baseline_7d_date="2026-11-29",delta_7d_pp="0.20") | kw
    def run_case(self,positions,verified=True,**kw):
        return assess(dict(positions=positions,**kw),self.today,verified)["level"]
    def test_empty(self): self.assertEqual(self.run_case([]),"insufficient_data")
    def test_unverified(self): self.assertEqual(self.run_case([self.p()],False),"observe")
    def test_boundary(self): self.assertEqual(self.run_case([self.p()]),"elevated")
    def test_below(self): self.assertEqual(self.run_case([self.p(delta_7d_pp="0.19")]),"observe")
    def test_decrease(self): self.assertEqual(self.run_case([self.p(delta_7d_pp="-0.50")]),"observe")
    def test_two(self): self.assertEqual(self.run_case([self.p(),self.p("B")]),"high")
    def test_duplicate(self): self.assertEqual(self.run_case([self.p(),self.p(" a ")]),"observe")
    def test_missing(self): self.assertEqual(self.run_case([self.p(),self.p("B",delta_7d_pp=None)]),"observe")
    def test_old_baseline(self): self.assertEqual(self.run_case([self.p(baseline_7d_date="2026-11-28")]),"observe")
    def test_no_new_report(self): self.assertEqual(self.run_case([self.p(position_date="2026-11-29")]),"observe")
    def test_future(self): self.assertEqual(self.run_case([self.p(position_date="2026-12-07")]),"observe")
    def test_conflict(self): self.assertEqual(self.run_case([self.p()],excluded_conflicts=1),"observe")
    def test_stale(self): self.assertEqual(self.run_case([self.p()],stale_holders=1),"observe")
    def test_threshold_exit(self): self.assertEqual(self.run_case([self.p()],below_threshold_holders=1),"observe")
    def test_impossible_sum(self): self.assertEqual(self.run_case([self.p()],sum_exceeds_100=True),"observe")
    def test_nan(self): self.assertEqual(self.run_case([self.p(delta_7d_pp="NaN")]),"observe")

if __name__=="__main__": unittest.main()
