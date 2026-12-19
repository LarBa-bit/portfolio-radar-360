import unittest
from insider_dashboard import merge
from insider_panel import panel

class TestDashboard(unittest.TestCase):
    def test_merge(self):
        day="2026-12-19"
        r=merge(panel("US0378331005",day),panel("DE0006231004",day),day)
        self.assertEqual(len(r["companies"]),3)
        self.assertEqual(r["companies"][2]["availability"],"unavailable")
    def test_wrong_identity(self):
        day="2026-12-19"
        with self.assertRaises(ValueError):
            merge(panel("DE0006231004",day),None,day)
    def test_wrong_date(self):
        with self.assertRaises(ValueError):
            merge(panel("US0378331005","2026-12-18"),None,"2026-12-19")

if __name__=="__main__":
    unittest.main()
