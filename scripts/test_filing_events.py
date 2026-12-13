import unittest
from filing_events import normalize,category

class TestEvents(unittest.TestCase):
    def test_normalize(self):
        f={"accessionNumber":"0000000123-26-000001","primaryDocument":"a.xml","filingDate":"2026-01-01","form":"4"}
        p={"cik":"0000000123","name":"Example","recent_filings":[f,f,dict(f,accessionNumber="0000000123-26-000002",form="4/A",filingDate="2026-01-02"),dict(f,accessionNumber="invalid")]}
        events,rejected=normalize([p])
        self.assertEqual(len(events),2)
        self.assertEqual(rejected,1)
        self.assertTrue(events[0]["amendment"])
        self.assertFalse(events[0]["identity_verified"])
        self.assertEqual(events[1]["category"],"insider_disclosure")
        self.assertIn("/123/000000012326000001/",events[1]["source_url"])
        with self.assertRaises(ValueError):
            normalize([dict(p,recent_filings=[f,dict(f,form="8-K")])])
    def test_categories(self):
        for form,expected in [("20-F","annual_report"),("10-Q","quarterly_report"),("6-K","company_disclosure"),("SC 13G/A","ownership_disclosure"),("UNKNOWN","other")]:
            self.assertEqual(category(form),expected)

if __name__=="__main__":
    unittest.main()
