import unittest
from insider_parser import parse

def fixture(code="P",direction="A",price="12.50"):
    return f"""<ownershipDocument><documentType>4</documentType><issuer><issuerCik>123</issuerCik></issuer><reportingOwner><reportingOwnerId><rptOwnerName>Example</rptOwnerName></reportingOwnerId></reportingOwner><nonDerivativeTable><nonDerivativeTransaction><transactionCoding><transactionCode>{code}</transactionCode></transactionCoding><transactionAmounts><transactionShares><value>100</value></transactionShares><transactionPricePerShare><value>{price}</value></transactionPricePerShare><transactionAcquiredDisposedCode><value>{direction}</value></transactionAcquiredDisposedCode></transactionAmounts></nonDerivativeTransaction></nonDerivativeTable></ownershipDocument>""".encode()

class TestParser(unittest.TestCase):
    def test_codes(self):
        for code,direction,kind in [("P","A","purchase"),("S","D","sale"),("A","A","award"),("M","A","exercise_or_conversion"),("F","D","tax_or_exercise_payment"),("G","D","gift"),("P","D","unclassified"),("X","A","other")]:
            with self.subTest(code=code):
                self.assertEqual(parse(fixture(code,direction),"0000000123")["transactions"][0]["category"],kind)
    def test_value(self):
        self.assertEqual(parse(fixture(),"0000000123")["transactions"][0]["reported_value_estimate"],"1250.00")
        self.assertIsNone(parse(fixture(price=""),"0000000123")["transactions"][0]["reported_value_estimate"])
        self.assertIsNone(parse(fixture(price="NaN"),"0000000123")["transactions"][0]["price"])
    def test_reject(self):
        with self.assertRaises(ValueError):
            parse(fixture(),"0000000124")
        with self.assertRaises(ValueError):
            parse(b"<!DOCTYPE x><x/>","0000000123")

if __name__=="__main__":
    unittest.main()
