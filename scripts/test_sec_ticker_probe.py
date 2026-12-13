import unittest
from sec_ticker_probe import parse

class TestSEC(unittest.TestCase):
    def test_directory(self):
        rows=parse({"fields":["ticker","name","exchange","cik"],"data":[["abc","Example","Nasdaq",123],["ABC","Example","Nasdaq",123],["ABC","Other","NYSE",456],["","Invalid","NYSE",789]]})
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]["cik"],"0000000123")
        self.assertEqual(rows[0]["ticker"],"ABC")
        self.assertNotIn("isin",rows[0])
    def test_bad_schema(self):
        with self.assertRaises(ValueError):
            parse({"fields":["cik"],"data":[]})
    def test_empty(self):
        with self.assertRaises(ValueError):
            parse({"fields":["cik","name","ticker","exchange"],"data":[]})

if __name__=="__main__":
    unittest.main()
