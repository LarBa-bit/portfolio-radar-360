import unittest
from insider_public import public_placeholder

class TestPublic(unittest.TestCase):
    def test_no_analysis_published(self):
        r=public_placeholder("2026-12-19")
        self.assertEqual(len(r["companies"]),3)
        for row in r["companies"]:
            self.assertEqual(row["status"],"gray")
            self.assertIsNone(row["metrics"])
            self.assertIsNone(row["data_as_of"])
            self.assertIsNone(row["risk_rating"])

if __name__=="__main__":
    unittest.main()
