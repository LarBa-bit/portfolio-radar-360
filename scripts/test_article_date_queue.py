import unittest
from datetime import datetime,timezone,timedelta
from article_date_queue import plan,record
NOW=datetime(2026,12,6,tzinfo=timezone.utc)
HOSTS={"example.invalid"}
def row(i=1,**kw): return {"url":f"https://example.invalid/{i}",**kw}
class Tests(unittest.TestCase):
    def test_disabled(self): self.assertEqual(plan([row()],{},NOW),[])
    def test_allowed(self): self.assertEqual(plan([row()],{},NOW,HOSTS),[row()["url"]])
    def test_limit(self): self.assertEqual(len(plan([row(i) for i in range(80)],{},NOW,HOSTS,100)),50)
    def test_duplicate(self): self.assertEqual(len(plan([row(),row()],{},NOW,HOSTS)),1)
    def test_wrong_host(self): self.assertEqual(plan([{"url":"https://example.invalid.evil/1"}],{},NOW,HOSTS),[])
    def test_credentials(self): self.assertEqual(plan([{"url":"https://user@example.invalid/1"}],{},NOW,HOSTS),[])
    def test_http(self): self.assertEqual(plan([{"url":"http://example.invalid/1"}],{},NOW,HOSTS),[])
    def test_found(self):
        c={};record(c,row()["url"],{"status":"found","published_at":"2026-12-01"},NOW)
        self.assertEqual(plan([row()],c,NOW,HOSTS),[])
    def test_retry(self):
        c={};record(c,row()["url"],{"status":"missing"},NOW)
        self.assertEqual(plan([row()],c,NOW,HOSTS),[])
        self.assertEqual(len(plan([row()],c,NOW+timedelta(days=1),HOSTS)),1)
    def test_backoff(self):
        c={};u=row()["url"];record(c,u,{"status":"missing"},NOW);record(c,u,{"status":"missing"},NOW)
        self.assertEqual(c[u]["retry_at"],(NOW+timedelta(days=2)).isoformat())
    def test_new_first(self):
        c={};record(c,row(1)["url"],{"status":"missing"},NOW-timedelta(days=2))
        self.assertEqual(plan([row(1),row(2)],c,NOW,HOSTS,1),[row(2)["url"]])
    def test_recent_first(self):
        self.assertEqual(plan([row(1,first_seen_at=(NOW-timedelta(days=1)).isoformat()),row(2,first_seen_at=NOW.isoformat())],{},NOW,HOSTS,1),[row(2)["url"]])
if __name__=="__main__": unittest.main(verbosity=2)
