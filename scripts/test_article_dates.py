import unittest
from datetime import datetime,timezone
from article_dates import extract
NOW=datetime(2026,12,6,tzinfo=timezone.utc)
def meta(p,v): return f'<meta property="article:{p}_time" content="{v}">'
class Tests(unittest.TestCase):
    def test_missing(self): self.assertEqual(extract("",NOW)["status"],"missing")
    def test_published(self): self.assertEqual(extract(meta("published","2025-01-01T12:00:00Z"),NOW)["published_at"],"2025-01-01T12:00:00+00:00")
    def test_modified_only(self): self.assertIsNone(extract(meta("modified","2025-01-01T12:00:00Z"),NOW)["published_at"])
    def test_conflict(self): self.assertEqual(extract(meta("published","2025-01-01T12:00:00Z")+meta("published","2025-01-02T12:00:00Z"),NOW)["status"],"conflicting_metadata")
    def test_timezone(self): self.assertEqual(extract(meta("published","2025-01-01T12:00:00"),NOW)["status"],"invalid_metadata")
    def test_date_only(self): self.assertEqual(extract(meta("published","2025-01-01"),NOW)["published_at"],"2025-01-01")
    def test_future_day(self): self.assertEqual(extract(meta("published","2027-01-01"),NOW)["status"],"invalid_metadata")
    def test_future(self): self.assertEqual(extract(meta("published","2027-01-01T12:00:00Z"),NOW)["status"],"invalid_metadata")
    def test_equivalent(self): self.assertEqual(extract(meta("published","2025-01-01T12:00:00Z")+meta("published","2025-01-01T13:00:00+01:00"),NOW)["status"],"found")
    def test_order(self): self.assertEqual(extract(meta("published","2025-01-02T12:00:00Z")+meta("modified","2025-01-01T12:00:00Z"),NOW)["status"],"conflicting_metadata")
    def test_jsonld(self): self.assertEqual(extract('<script type="application/ld+json">{"@graph":[{"@type":"NewsArticle","datePublished":"2025-01-01T12:00:00Z"}]}</script>',NOW)["status"],"found")
    def test_nonarticle(self): self.assertEqual(extract('<script type="application/ld+json">{"@type":"Organization","datePublished":"2025-01-01T12:00:00Z"}</script>',NOW)["status"],"missing")
    def test_limit(self): self.assertEqual(extract("x"*2000001,NOW)["status"],"invalid_input")
if __name__=="__main__": unittest.main(verbosity=2)
