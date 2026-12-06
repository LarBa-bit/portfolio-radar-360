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
if __name__=="__main__": unittest.main(verbosity=2)
