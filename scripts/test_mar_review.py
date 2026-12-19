import unittest
from datetime import date
from mar_review import review

class TestReview(unittest.TestCase):
    def test_windows_and_exclusions(self):
        row={"isin":"DE0006231004","status":"structured_candidate","transaction_date":"2026-12-01","publication_date":"2026-12-02","category":"sale"}
        rows=[row,dict(row,category="tax_related"),dict(row,isin="other"),dict(row,status="review_required"),dict(row,publication_date="2027-01-01"),dict(row,transaction_date="2026-10-01")]
        r=review(rows,date(2026,12,19))
        self.assertEqual(r["windows"]["30"],{"sale":1,"tax_related":1})
        self.assertEqual(r["windows"]["90"]["sale"],2)
        self.assertEqual(sum(r["excluded"].values()),3)
        self.assertEqual(r["status"],"yellow")
        self.assertIsNone(r["risk_rating"])
    def test_no_clearance(self):
        self.assertEqual(review([],date(2026,12,19))["status"],"gray")

if __name__=="__main__":
    unittest.main()
