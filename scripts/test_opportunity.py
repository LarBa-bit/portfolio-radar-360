import unittest
from opportunity import build, priority, WEIGHTS

def signal(category, event="a", company="ABC", **extra):
    return dict(company_id=company, company=company, category=category,
                event_id=event, url="https://example.com/" + event, **extra)

class OpportunityTests(unittest.TestCase):
    def test_maximum(self):
        self.assertEqual(build([signal(c, c) for c in WEIGHTS])[0]["score"], 100)

    def test_penalties(self):
        for level, points in [("high",30),("medium",15),("low",5)]:
            with self.subTest(level=level):
                row = build([signal("insider_buy"), signal("risk","b",risk_level=level)])[0]
                self.assertEqual(row["score"], 30-points)
                self.assertEqual(row["risk_deduction"], points)

    def test_floor(self):
        self.assertEqual(build([signal("growth"),signal("risk","b",risk_level="high")])[0]["score"],0)

    def test_duplicate_category(self):
        self.assertEqual(build([signal("growth"),signal("growth","b")])[0]["score"],20)

    def test_duplicate_event(self):
        self.assertEqual(build([signal("growth"),signal("major_order")])[0]["score"],25)

    def test_duplicate_risk(self):
        self.assertEqual(build([signal("insider_buy"),signal("risk","b",risk_level="low"),
                                signal("risk","b",risk_level="medium")])[0]["score"],15)

    def test_identity_and_sort(self):
        rows = build([signal("growth",company="abc"),signal("insider_buy","b",company="ABC"),
                      signal("growth",company="XYZ")])
        self.assertEqual([(r["company_id"],r["score"]) for r in rows],[("ABC",50),("XYZ",20)])

    def test_invalid_evidence(self):
        self.assertEqual(build([{},signal("growth",company=""),signal("growth",event=""),
                                dict(signal("growth"),url="http://example.com")]),[])

    def test_no_positive_evidence(self):
        self.assertEqual(build([signal("risk",risk_level="high"),signal("unknown")]),[])

    def test_priority_boundaries(self):
        for score, expected in [(0,"low"),(39,"low"),(40,"watch"),(59,"watch"),
                                (60,"interesting"),(79,"interesting"),(80,"very_high"),(100,"very_high")]:
            self.assertEqual(priority(score),expected)

    def test_explanation(self):
        row = build([signal("growth"),signal("risk","b",risk_level="low")])[0]
        self.assertEqual(row["positive_reasons"][0]["points"],20)
        self.assertEqual(row["risk_reasons"][0]["points"],5)
        self.assertEqual(row["status"],"research_hint")

if __name__ == "__main__":
    unittest.main(verbosity=2)
