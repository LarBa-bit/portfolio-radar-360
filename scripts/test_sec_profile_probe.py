import unittest
from sec_profile_probe import parse

class TestProfile(unittest.TestCase):
    def test_profile(self):
        p={"cik":123,"name":"Example","filings":{"recent":{"form":["4","10-K"],"filingDate":["2026-01-02","2026-01-01"],"accessionNumber":["a","b"],"primaryDocument":["a.xml","b.htm"]}}}
        result=parse(p,"0000000123")
        self.assertEqual(result["recent_form_counts"],{"4":1,"10-K":1})
        self.assertFalse(result["identity_verified"])
        self.assertIsNone(result["lei"])
        with self.assertRaises(ValueError):
            parse(p,"0000000124")
        p["filings"]["recent"]["form"].append("8-K")
        with self.assertRaises(ValueError):
            parse(p,"0000000123")

if __name__=="__main__":
    unittest.main()
