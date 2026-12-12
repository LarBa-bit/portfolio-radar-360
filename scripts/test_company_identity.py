import unittest
from company_identity import IdentityIndex

class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.index = IdentityIndex([
            {"issuer_id":"a","name":"Example AG","isin":"DE0000000010","wkn":"000001","cik":"123","aliases":["Example"],"listings":[{"mic":"XETR","ticker":"EX"}]},
            {"issuer_id":"a","isin":"DE0000000028"},
            {"issuer_id":"b","name":"Other AG","aliases":["Example"],"listings":[{"mic":"XNYS","ticker":"EX"}]},
        ])
    def test_isin(self):
        self.assertEqual(self.index.resolve(isin="de0000000010")["issuer_id"],"a")
    def test_share_classes(self):
        self.assertEqual(self.index.resolve(isin="DE0000000028")["issuer_id"],"a")
    def test_cik(self):
        self.assertEqual(self.index.resolve(cik="0000000123")["issuer_id"],"a")
    def test_ambiguous(self):
        self.assertEqual(self.index.resolve(name="Example")["status"],"ambiguous")
    def test_disambiguate(self):
        self.assertEqual(self.index.resolve(name="Example",wkn="000001")["issuer_id"],"a")
    def test_conflict(self):
        self.assertEqual(self.index.resolve(name="Other AG",cik="123")["status"],"conflict")
    def test_unknown(self):
        self.assertEqual(self.index.resolve(name="Unknown")["status"],"unknown")
    def test_unverified(self):
        self.assertEqual(self.index.resolve(cik="123",name="Unknown")["status"],"unverified")
    def test_listing(self):
        self.assertEqual(self.index.resolve(listing="XNYS:EX")["issuer_id"],"b")
    def test_bare_ticker(self):
        with self.assertRaises(ValueError):
            self.index.resolve(ticker="EX")

if __name__ == "__main__":
    unittest.main()
