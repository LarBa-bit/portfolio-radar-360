import unittest
from eu_filings import normalize, valid_isin, empty_output

class SchemaTests(unittest.TestCase):
    def setUp(self):
        self.raw={"source":"fixture","company":"Example AG","title":"Test disclosure",
                  "url":"https://example.invalid/1","published_at":"2026-12-05T12:00:00+01:00",
                  "type":"ad_hoc","isin":"DE0007164600"}
    def test_isin_valid(self): self.assertTrue(valid_isin("DE0007164600"))
    def test_isin_invalid(self): self.assertFalse(valid_isin("DE0007164601"))
    def test_normalize(self): self.assertEqual(normalize(self.raw)["company"],"Example AG")
    def test_timezone(self): self.assertEqual(normalize(self.raw)["published_at"],"2026-12-05T11:00:00+00:00")
    def test_missing_timezone(self):
        with self.assertRaises(ValueError): normalize(dict(self.raw,published_at="2026-12-05T12:00:00"))
    def test_missing_isin(self): self.assertIsNone(normalize(dict(self.raw,isin=None))["isin"])
    def test_bad_isin(self):
        with self.assertRaises(ValueError): normalize(dict(self.raw,isin="DE0007164601"))
    def test_bad_url(self):
        with self.assertRaises(ValueError): normalize(dict(self.raw,url="javascript:alert(1)"))
    def test_credentials(self):
        with self.assertRaises(ValueError): normalize(dict(self.raw,url="https://user@example.invalid/1"))
    def test_type(self):
        with self.assertRaises(ValueError): normalize(dict(self.raw,type="unknown"))
    def test_missing_title(self):
        with self.assertRaises(ValueError): normalize(dict(self.raw,title=""))
    def test_stable_id(self): self.assertEqual(normalize(self.raw)["id"],normalize(dict(self.raw,title="Updated"))["id"])
    def test_unverified(self): self.assertEqual(normalize(self.raw)["identity_status"],"unverified")
    def test_empty(self):
        result=empty_output()
        self.assertEqual(result["items"],[])
        self.assertEqual(result["sources"],[])
        self.assertEqual(result["status"],"awaiting_approved_sources")

if __name__=="__main__": unittest.main()
