import unittest
from sec_identity import candidates

class TestIdentity(unittest.TestCase):
    def test_candidates(self):
        security={"isin":"US0378331005","issuer_lei":"A"*20,"issuer_mapping_status":"unique","issuer_details":{"name":"Apple Inc."},"listings":[{"ticker":"AAPL"}]}
        row={"name":"APPLE INC","ticker":"AAPL","cik":"0000320193","exchange":"Nasdaq"}
        result=candidates([security],[row])[0]
        self.assertEqual(result["status"],"candidate")
        self.assertFalse(result["identity_verified"])
        self.assertEqual(candidates([security],[dict(row,name="Other")])[0]["status"],"unmatched")
        self.assertEqual(candidates([security],[dict(row,ticker="OTHER")])[0]["status"],"unmatched")
        self.assertEqual(candidates([security],[row,dict(row,cik="0000000001")])[0]["status"],"ambiguous")
        self.assertEqual(candidates([dict(security,issuer_mapping_status="ambiguous")],[row]),[])

if __name__=="__main__":
    unittest.main()
