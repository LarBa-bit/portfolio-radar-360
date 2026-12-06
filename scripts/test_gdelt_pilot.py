import unittest
from datetime import datetime,timezone
from gdelt_pilot import normalize
NOW=datetime(2026,12,6,tzinfo=timezone.utc)
def row(i=1,**kw): return {"url":f"https://example.invalid/{i}","seendate":"20261205T120000Z",**kw}
class Tests(unittest.TestCase):
    def test_seen_not_published(self):
        r=normalize({"articles":[row()]},NOW)[0]
        self.assertIsNone(r["original_published_at"])
        self.assertEqual(r["gdelt_seen_at"],"2026-12-05T12:00:00+00:00")
    def test_limit(self): self.assertEqual(len(normalize({"articles":[row(i) for i in range(80)]},NOW)),50)
    def test_duplicate(self): self.assertEqual(len(normalize({"articles":[row(),row()]},NOW)),1)
    def test_invalid(self): self.assertEqual(normalize({"articles":[row(url="http://example.invalid"),row(seendate="bad"),row(seendate="20271205T120000Z")]},NOW),[])
    def test_bad_payload(self):
        with self.assertRaises(ValueError): normalize({},NOW)
    def test_no_title(self): self.assertNotIn("title",normalize({"articles":[row(title="test")]},NOW)[0])
if __name__=="__main__": unittest.main(verbosity=2)
