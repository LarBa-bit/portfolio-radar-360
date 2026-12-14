import unittest
from insider_footnotes import analyze

class TestFootnotes(unittest.TestCase):
    def test_topics(self):
        note="Not pursuant to Rule 10b5-1. Weighted-average sale price. Tax withholding."
        r=analyze({"footnotes":{"F1":note,"F2":"Gift"}},{"footnote_ids":["F1","F1"]})
        self.assertEqual(r["topics"],["tax","trading_plan","weighted_average_price"])
        self.assertEqual(r["evidence"][0]["text"],note)
        self.assertEqual(r["interpretation"],"mentions_only")
        self.assertEqual(len(r["evidence"]),1)
    def test_missing(self):
        r=analyze({"footnotes":{"F1":"Restricted stock units"}},{"footnote_ids":["F1","F2"]})
        self.assertEqual(r["status"],"missing_reference")
        self.assertEqual(r["missing_ids"],["F2"])
        self.assertEqual(r["topics"],["equity_compensation"])
    def test_no_links(self):
        self.assertEqual(analyze({"footnotes":{"F1":"Gift"}},{"footnote_ids":[]})["topics"],[])
        self.assertEqual(analyze({}, {})["status"],"no_linked_notes")

if __name__=="__main__":
    unittest.main()
