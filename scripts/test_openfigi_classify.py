import unittest
from openfigi_classify import summarize

def row(a,b,share="X",exchange="GR",ticker="ABC"):
    return dict(securityType=a,securityType2=b,shareClassFIGI=share,exchCode=exchange,ticker=ticker)

class TestClassification(unittest.TestCase):
    def test_stock_duplicates(self):
        r=row("Common Stock","Common Stock")
        s=summarize("sample",{"data":[r,r]})
        self.assertEqual(s["category"],"stock")
        self.assertEqual(len(s["listings"]),1)
    def test_etp(self):
        self.assertEqual(summarize("sample",{"data":[row("ETP","Mutual Fund")]})["status"],"subtype_unverified")
    def test_mixed(self):
        self.assertEqual(summarize("sample",{"data":[row("ETP","Mutual Fund"),row("Financial commodity spot.","Comdty","Y")]})["status"],"review")
    def test_commodity_etp(self):
        s=summarize("sample",{"data":[row("ETP","Mutual Fund"),row("Financial commodity spot.","Comdty")]})
        self.assertEqual(s["category"],"etp")
        self.assertEqual(s["status"],"subtype_unverified")
    def test_multiple_classes(self):
        self.assertEqual(summarize("sample",{"data":[row("Common Stock","Common Stock"),row("Common Stock","Common Stock","Y")]})["status"],"review")
    def test_missing(self):
        self.assertEqual(summarize("sample",{"warning":"No results"})["status"],"unresolved")

if __name__=="__main__":
    unittest.main()
