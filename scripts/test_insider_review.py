import unittest
from insider_review import review

class TestReview(unittest.TestCase):
    def setUp(self):
        self.rows=[{"issuer_cik":"1","as_of":"2026-12-14"}]
    def test_overlap(self):
        findings=[{"issuer_cik":"1","status":"review_candidate","kind":k} for k in ("historical_comparison","historical_comparison","series_quantity_change")]
        r=review(self.rows,findings)[0]
        self.assertEqual(r["status"],"yellow")
        self.assertEqual(len(r["independent_evidence_families"]),1)
        self.assertIsNone(r["risk_rating"])
    def test_limited(self):
        r=review(self.rows,[{"issuer_cik":"1","status":"limited_baseline"}])[0]
        self.assertEqual(r["status"],"gray")
    def test_no_findings(self):
        self.assertEqual(review(self.rows,[])[0]["status"],"gray")
        self.assertEqual(review([],[]),[])
    def test_issuer_isolation(self):
        self.assertEqual(review(self.rows,[{"issuer_cik":"2","status":"review_candidate"}])[0]["status"],"gray")

if __name__=="__main__":
    unittest.main()
