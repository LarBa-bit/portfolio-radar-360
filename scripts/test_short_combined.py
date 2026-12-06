import unittest
from datetime import datetime, timezone
from short_combined import combine

class CombinedTests(unittest.TestCase):
    now=datetime(2026,12,6,12,tzinfo=timezone.utc)
    def p(self,**kw):
        return dict(level="high",isin="DE0007164600",qualifying_holders=[dict(holder="A",position_date="2026-12-05"),dict(holder="B",position_date="2026-12-06")]) | kw
    def e(self,**kw):
        return dict(source="fixture",isin="DE0007164600",identity_status="verified",confirmation_status="verified_original",event_status="headline_hint",event_direction="risk",event_category="profit_warning",type="ad_hoc",published_at="2026-12-04T12:00:00Z",url="https://example.invalid/1",title="Fixture") | kw
    def run_case(self,e=None,p=None,sources=("fixture",)):
        return combine(p or self.p(),[self.e()] if e is None else e,self.now,sources)
    def test_valid(self): self.assertEqual(self.run_case()["combined_level"],"very_high")
    def test_no_events(self): self.assertEqual(self.run_case([])["combined_level"],"high")
    def test_unapproved(self): self.assertEqual(self.run_case(sources=())["combined_level"],"high")
    def test_identity(self): self.assertEqual(self.run_case([self.e(identity_status="unverified")])["combined_level"],"high")
    def test_original(self): self.assertEqual(self.run_case([self.e(confirmation_status="unknown")])["combined_level"],"high")
    def test_wrong_isin(self): self.assertEqual(self.run_case([self.e(isin="DE0007236101")])["combined_level"],"high")
    def test_rumor(self): self.assertEqual(self.run_case([self.e(event_status="uncertain_or_negated")])["combined_level"],"high")
    def test_prior(self): self.assertEqual(self.run_case([self.e(event_status="prior_or_update")])["combined_level"],"high")
    def test_old(self): self.assertEqual(self.run_case([self.e(published_at="2026-11-29T11:59:59Z")])["combined_level"],"high")
    def test_future(self): self.assertEqual(self.run_case([self.e(published_at="2026-12-06T13:00:00Z")])["combined_level"],"high")
    def test_duplicate(self): self.assertEqual(len(self.run_case([self.e(),self.e(url="https://example.invalid/2")])["linked_events"]),1)
    def test_possible_duplicate(self): self.assertEqual(self.run_case([self.e(possible_duplicates=["x"])])["combined_level"],"high")
    def test_low_priority(self): self.assertEqual(self.run_case(p=self.p(level="elevated"))["combined_level"],"elevated")
    def test_invalid_url(self): self.assertEqual(self.run_case([self.e(url="http://example.invalid")])["combined_level"],"high")
    def test_positive(self): self.assertEqual(self.run_case([self.e(event_direction="chance")])["combined_level"],"high")
    def test_preserve(self): self.assertEqual(self.run_case()["level"],"high")
if __name__=="__main__": unittest.main()
