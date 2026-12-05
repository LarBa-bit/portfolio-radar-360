import unittest
from opportunity_collect import collect

def data(*items, errors=None):
    return {"items": list(items), "errors": errors or []}

def insider(kind="P", ticker="ABC"):
    return {"company":"Example Inc", "ticker":ticker, "kind":kind,
            "url":"https://www.sec.gov/example", "date":"2026-12-04"}

def headline(title, **extra):
    return dict(title=title, url="https://example.com/news", **extra)

class AdapterTests(unittest.TestCase):
    def test_buy(self):
        self.assertEqual(collect(data(),data(insider()),data())["items"][0]["score"],30)
    def test_sale(self):
        self.assertEqual(collect(data(),data(insider("S")),data())["items"],[])
    def test_exact_name(self):
        rows=collect(data(headline("Example Inc: Großauftrag")),data(insider()),data())["items"]
        self.assertEqual(rows[0]["score"],55)
    def test_unknown_name(self):
        self.assertEqual(collect(data(headline("Other Inc: Großauftrag")),data(),data())["items"],[])
    def test_ambiguous_name(self):
        rows=collect(data(headline("Example Inc: Großauftrag")),data(insider("S"),insider("S","XYZ")),data())["items"]
        self.assertEqual(rows,[])
    def test_negation(self):
        rows=collect(data(headline("Example Inc: kein Großauftrag")),data(insider()),data())["items"]
        self.assertEqual(rows[0]["score"],30)
    def test_duplicate(self):
        h=headline("Example Inc: Großauftrag")
        self.assertEqual(collect(data(h,h),data(insider()),data())["items"][0]["score"],55)
    def test_risk(self):
        h=headline("Example Inc: Gewinnwarnung",level="high")
        self.assertEqual(collect(data(),data(insider()),data(h))["items"][0]["score"],0)
    def test_errors(self):
        result=collect(data(errors=["timeout"]),data(),data())
        self.assertEqual(result["errors"]["news"],["timeout"])
    def test_source(self):
        row=collect(data(),data(insider()),data())["items"][0]
        self.assertEqual(row["positive_reasons"][0]["evidence"]["source"],"SEC Form 4")

    def test_without_colon(self):
        rows=collect(data(headline("Example Inc erhält Großauftrag")),data(insider()),data())["items"]
        self.assertEqual(rows[0]["score"],55)
    def test_english(self):
        rows=collect(data(headline("Example Inc wins major contract")),data(insider()),data())["items"]
        self.assertEqual(rows[0]["score"],55)
    def test_english_negative(self):
        rows=collect(data(headline("Example Inc loses major contract")),data(insider()),data())["items"]
        self.assertEqual(rows[0]["score"],30)
    def test_two_issuers(self):
        other=dict(insider("S","XYZ"),company="Other Corp")
        rows=collect(data(headline("Example Inc and Other Corp strategic partnership")),data(insider(),other),data())["items"]
        self.assertEqual(rows[0]["score"],30)
    def test_legal_suffix_alias(self):
        issuer=dict(insider(),company="Example Robotics Corp")
        rows=collect(data(headline("Example Robotics wins major contract")),data(issuer),data())["items"]
        self.assertEqual(rows[0]["score"],55)

if __name__ == "__main__":
    unittest.main(verbosity=2)
