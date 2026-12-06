import unittest
from short_positions import normalize,analyze

class ShortTests(unittest.TestCase):
    def row(self,**kw):
        return dict(source="fixture",holder="Example Fund",company="Example AG",isin="DE0007164600",url="https://example.invalid/1",position_date="2026-12-01",status="public",percent="0.60") | kw
    def test_first(self): self.assertEqual(analyze([self.row()])[0]["change"],"first_observed")
    def test_increase(self): self.assertEqual(analyze([self.row(),self.row(position_date="2026-12-02",percent="0.80")])[-1]["delta_pp"],"0.20")
    def test_decrease(self): self.assertEqual(analyze([self.row(),self.row(position_date="2026-12-02",percent="0.50")])[-1]["change"],"decreased")
    def test_unchanged(self): self.assertEqual(analyze([self.row(),self.row(position_date="2026-12-02")])[-1]["change"],"unchanged")
    def test_below(self):
        x=analyze([self.row(),self.row(position_date="2026-12-02",status="below_threshold",percent=None)])[-1]
        self.assertEqual((x["change"],x["delta_pp"]),("below_threshold",None))
    def test_return(self): self.assertEqual(analyze([self.row(status="below_threshold",percent=None),self.row(position_date="2026-12-02")])[-1]["change"],"public_again")
    def test_duplicate(self): self.assertEqual(len(analyze([self.row(),self.row()])),1)
    def test_conflict(self): self.assertEqual(analyze([self.row(),self.row(percent="0.70")])[0]["change"],"conflicting_reports")
    def test_sources(self): self.assertTrue(all(x["change"]=="first_observed" for x in analyze([self.row(),self.row(source="other")])))
    def test_holders(self): self.assertEqual(len(analyze([self.row(),self.row(holder="Other Fund")])),2)
    def test_invalid_percent(self):
        for p in ["NaN","Infinity","-1","101","0.49",None,True]:
            with self.subTest(p=p),self.assertRaises(ValueError): normalize(self.row(percent=p))
    def test_invalid_isin(self):
        with self.assertRaises(ValueError): normalize(self.row(isin="DE0007164601"))
    def test_invalid_url(self):
        with self.assertRaises(ValueError): normalize(self.row(url="http://example.invalid"))
    def test_future(self):
        with self.assertRaises(ValueError): normalize(self.row(position_date="2099-01-01"))

if __name__=="__main__": unittest.main()
