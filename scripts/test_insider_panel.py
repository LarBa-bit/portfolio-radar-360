import unittest
from insider_panel import panel

class TestPanel(unittest.TestCase):
    def test_missing(self):
        r=panel("DE0007030009","2026-12-19")
        self.assertEqual((r["status"],r["availability"],r["metrics"]),("gray","unavailable",None))
    def test_sec(self):
        r=panel("US0378331005","2026-12-19",{"issuer_cik":"0000320193","as_of":"2026-12-19","status":"yellow","coverage":"partial_pilot_transaction_dates","reason":"observed_activity_requires_context","risk_rating":None,"review_candidates":2,"limited_baseline":7,"observations":[{"private":"not exported"}]})
        self.assertEqual(r["metrics"]["kind"],"review_observations")
        self.assertEqual(r["status"],"yellow")
        self.assertNotIn("observations",r)
    def test_mar(self):
        review={"isin":"DE0006231004","as_of":"2026-12-18","status":"yellow","coverage":"unverified","reason":"explicit_purchase_or_sale_candidate","risk_rating":None,"windows":{"30":{"purchase":1}},"excluded":{}}
        r=panel("DE0006231004","2026-12-19",review)
        self.assertEqual((r["status"],r["availability"]),("gray","stale"))
        self.assertEqual(r["metrics"]["kind"],"provisional_candidate_counts")
        with self.assertRaises(ValueError):
            panel("DE0007030009","2026-12-19",review)
    def test_future(self):
        with self.assertRaises(ValueError):
            panel("DE0006231004","2026-12-19",{"isin":"DE0006231004","as_of":"2026-12-20"})

if __name__=="__main__":
    unittest.main()
