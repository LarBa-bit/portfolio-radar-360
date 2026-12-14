import unittest
from insider_holdings import analyze

class TestHoldings(unittest.TestCase):
    def test_estimates(self):
        doc={"form":"4","owners":[{}]}
        row={"table":"nonDerivativeTable","ownership":"D","security":"Common Stock","code":"S","direction":"D","shares":"25","shares_after":"75"}
        self.assertEqual(analyze(doc,row)["change_pct"],"-25.00")
        self.assertEqual(analyze(doc,dict(row,code="P",direction="A"))["change_pct"],"50.00")
        self.assertIsNone(analyze(doc,dict(row,code="P",direction="A",shares_after="25"))["change_pct"])
        self.assertEqual(analyze(doc,dict(row,code="P",direction="A",shares_after="10"))["status"],"inconsistent_balance")
        self.assertEqual(analyze(doc,dict(row,shares_after=None))["status"],"missing_or_invalid_amount")
        self.assertEqual(analyze(doc,dict(row,ownership="I"))["status"],"unsupported_security_or_ownership")
        self.assertEqual(analyze(dict(doc,owners=[{},{}]),row)["status"],"owner_ambiguous")
        self.assertEqual(analyze(dict(doc,form="4/A"),row)["status"],"amendment_unresolved")

if __name__=="__main__":
    unittest.main()
