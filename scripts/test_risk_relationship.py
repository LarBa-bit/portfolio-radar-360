import unittest
from risk_relationship import classify_relationship as classify, annotate
class Tests(unittest.TestCase):
    def test_indirect(self):
        r=classify("Siemens: Drastische Gewinnwarnung von Hexagon belastet die Aktie")
        self.assertEqual((r["relationship"],r["subject"],r["actor"]),("indirect","Siemens","Hexagon"))
    def test_direct(self): self.assertEqual(classify("Firma meldet eine Gewinnwarnung")["relationship"],"direct")
    def test_english(self): self.assertEqual(classify("Acme Inc. issues a profit warning")["relationship"],"direct")
    def test_sector(self): self.assertEqual(classify("Branchenweit Lieferengpässe")["relationship"],"sector")
    def test_ambiguous(self): self.assertEqual(classify("Siemens: Gewinnwarnung")["relationship"],"unclear")
    def test_negated(self): self.assertEqual(classify("Firma meldet keine Gewinnwarnung")["relationship"],"unclear")
    def test_question(self): self.assertEqual(classify("Firma meldet Gewinnwarnung?")["relationship"],"unclear")
    def test_same(self): self.assertEqual(classify("Firma: Gewinnwarnung von Firma belastet die Aktie")["relationship"],"unclear")
    def test_multiple(self): self.assertEqual(classify("Firma und Partner melden Gewinnwarnung")["relationship"],"unclear")
    def test_baseline(self):
        data={"items":[{"title":"Firma meldet Gewinnwarnung","level":"high"}]}
        r=annotate(data)
        self.assertEqual(r["items"][0]["level"],"high")
        self.assertNotIn("relationship",data["items"][0])
    def test_expanded_direct(self):
        for title in ["Firma beantragt Insolvenz","Firma meldet Bilanzprobleme","Firma senkt die Umsatzprognose","Firma verliert einen Großauftrag","Firma meldet Produktionsstopp","Firma meldet Finanzierungsschwierigkeiten","Acme faces regulatory investigation","Acme files for bankruptcy"]:
            with self.subTest(title=title): self.assertEqual(classify(title)["relationship"],"direct")
    def test_expanded_indirect(self):
        for title in ["Firma: Insolvenz von Partner belastet die Aktie","Firma: Produktionsstopp bei Zulieferer trifft die Aktie"]:
            with self.subTest(title=title): self.assertEqual(classify(title)["relationship"],"indirect")
    def test_analyst_context(self):
        r=annotate({"items":[{"title":"Firma: Gewinnwarnung - Kursziel sinkt - Aktienanalyse"}]})["items"][0]
        self.assertEqual(r["source_hint"],"analyst_context")
        self.assertEqual(r["relationship"],"unclear")
    def test_uncertain_expanded(self):
        self.assertEqual(classify("Firma könnte Insolvenz beantragen")["relationship"],"unclear")
    def test_multiple_expanded(self):
        self.assertEqual(classify("Firma und Partner meldet Produktionsstopp")["relationship"],"unclear")
    def test_diagnostic_reasons(self):
        for title,reason in [(None,"invalid_title"),("Firma meldet Gewinnwarnung?","uncertainty_or_negation"),("Firma: Gewinnwarnung von Firma belastet die Aktie","ambiguous_third_party_names"),("Firma und Partner meldet Produktionsstopp","ambiguous_subject"),("Firma: Gewinnwarnung","no_explicit_relationship")]:
            with self.subTest(title=title):
                r=classify(title)
                self.assertEqual(r["relationship"],"unclear")
                self.assertEqual(r["reason"],reason)
    def test_reporting_direct(self):
        for title in ['Acme delays 10-Q report','Acme verschiebt Quartalsbericht: Aktie fällt','Acme acknowledges "material weaknesses in its internal control over financial reporting"','Acme meldet Schwächen in den Finanzkontrollen']:
            with self.subTest(title=title):
                r=classify(title)
                self.assertEqual((r["relationship"],r["subject"]),("direct","Acme"))
    def test_separate_question(self):
        self.assertEqual(classify("Acme delays 10-Q report. What else don't investors know? - Example")["relationship"],"direct")
    def test_reporting_uncertain(self):
        for title in ["Acme delays 10-Q report?","Acme could delay 10-Q report","Acme delays 10-Q report if needed","Acme shares fall as analysts report expected filing delay","Acme delays 10-Q report, reportedly"]:
            with self.subTest(title=title): self.assertEqual(classify(title)["relationship"],"unclear")
    def test_third_party_not_direct(self):
        self.assertEqual(classify("Major Tech Stocks Tumble Amid Acme Filing Delay")["relationship"],"unclear")
if __name__=="__main__": unittest.main(verbosity=2)
