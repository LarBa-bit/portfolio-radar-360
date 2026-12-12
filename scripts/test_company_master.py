import unittest
from company_master import merge

class MasterTests(unittest.TestCase):
    def setUp(self):
        self.d={"status":"ok","securities":[{"isin":"A"},{"isin":"B"}]}
        self.c={"status":"ok","source_date":"2026-12-11","mapping":{"A":"L"}}
    def test_fresh(self):
        o,p=merge(self.d,self.c,{})
        self.assertEqual(o["securities"][0]["issuer_id"],"LEI:L")
        self.assertIsNone(o["securities"][1]["issuer_id"])
    def test_cache(self):
        _,p=merge(self.d,self.c,{})
        o,_=merge(self.d,{"status":"unavailable"},p)
        self.assertEqual(o["securities"][0]["identity_status"],"cached_link")
    def test_conflict(self):
        _,p=merge(self.d,self.c,{})
        o,q=merge(self.d,{**self.c,"mapping":{"A":"X"}},p)
        self.assertEqual(o["status"],"quarantined")
        self.assertIsNone(o["securities"][0]["issuer_id"])
        self.assertEqual(p,q)
    def test_old_date(self):
        _,p=merge(self.d,self.c,{})
        o,q=merge(self.d,{**self.c,"source_date":"2026-12-10"},p)
        self.assertEqual(o["status"],"cached")
        self.assertEqual(p,q)

if __name__=="__main__":
    unittest.main()
