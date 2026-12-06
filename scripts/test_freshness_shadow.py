import unittest
from datetime import datetime,timezone,timedelta
from opportunity import build
from freshness_shadow import compare
NOW=datetime(2026,12,6,tzinfo=timezone.utc)
def signal(category="major_order",url="a",**kw):
    return dict(company_id="ABC",company="ABC",category=category,event_id=url,url="https://example.com/"+url,**kw)
def run(signals,items):
    baseline=build(signals)
    return compare(signals,{},{"items":items},baseline,NOW)["items"][0]
def item(url="a",**kw): return dict(url="https://example.com/"+url,**kw)
class Tests(unittest.TestCase):
    def test_unknown(self): self.assertEqual(run([signal()],[item()])["delta"],0)
    def test_recent(self): self.assertEqual(run([signal()],[item(first_seen_at=NOW.isoformat())])["delta"],0)
    def test_old(self): self.assertEqual(run([signal()],[item(first_seen_at=(NOW-timedelta(days=4)).isoformat())])["shadow_score"],0)
    def test_changed(self): self.assertEqual(run([signal()],[item(feed_date_changes=2)])["shadow_score"],0)
    def test_risk(self):
        r=run([signal(),signal("risk","b",risk_level="high")],[item("b",feed_date_changes=2)])
        self.assertEqual(r["risk_deduction"],30)
    def test_insider(self): self.assertEqual(run([signal("insider_buy")],[item(feed_date_changes=2)])["delta"],0)
    def test_alternative(self): self.assertEqual(run([signal(),signal(url="b")],[item(feed_date_changes=1),item("b")])["delta"],0)
    def test_future(self): self.assertEqual(run([signal()],[item(first_seen_at=(NOW+timedelta(days=5)).isoformat())])["delta"],0)
    def test_baseline_unchanged(self):
        s=[signal()]; b=build(s); compare(s,{},{"items":[item(feed_date_changes=1)]},b,NOW); self.assertEqual(b,build(s))
if __name__=="__main__": unittest.main(verbosity=2)
