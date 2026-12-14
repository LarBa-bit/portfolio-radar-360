import unittest
from datetime import date
from decimal import Decimal
from insider_anomalies import observations

def comparison(active=6,ratio=2):
    return {"issuer_cik":"1","owner_cik":None,"code":"S","plan":"all","current":{"rows":3,"owners":3},"ratio":{k:Decimal(ratio) for k in ("value","shares","trade_days","mean_row_shares","owners")},"active_baseline_windows":active,"coverage":"partial_pilot_transaction_dates"}

class TestObservations(unittest.TestCase):
    def test_threshold(self):
        now=date(2026,12,14)
        self.assertEqual(observations([comparison(ratio=1)],[],now),[])
        r=observations([comparison()],[],now)[0]
        self.assertEqual(r["status"],"review_candidate")
        self.assertEqual(len(r["hits"]),5)
    def test_weak(self):
        r=observations([comparison(active=2)],[],date(2026,12,14))[0]
        self.assertEqual(r["status"],"limited_baseline")
    def test_series(self):
        p={"issuer_cik":"1","owner_cik":"2","code":"S","regular_series":[{"plan_status":"reported","dates":["2026-10-25","2026-11-01","2026-11-08"],"total_shares":"30"},{"plan_status":"reported","dates":["2026-11-22","2026-11-29","2026-12-06"],"total_shares":"45"}]}
        r=observations([], [p],date(2026,12,14))
        self.assertEqual(r[0]["kind"],"series_quantity_change")
        self.assertEqual(r[0]["ratio"],"1.5")
        self.assertEqual(observations([], [p],date(2027,1,1)),[])

if __name__=="__main__":
    unittest.main()
