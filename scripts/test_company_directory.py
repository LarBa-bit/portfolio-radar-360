import unittest
from company_directory import build

class DirectoryTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(build([]), [])
    def test_no_name_merge(self):
        rows = build([{"isin":"A","name":"Example"},{"isin":"B","name":"Example"}])
        self.assertEqual(len(rows),2)
        self.assertTrue(all(r["issuer_id"] is None for r in rows))
    def test_duplicate(self):
        row={"isin":"A","name":"Example"}
        self.assertEqual(len(build([row,row])),1)
    def test_names(self):
        rows=build([{"isin":"A","name":"Example"},{"isin":"A","name":"Example AG"}])
        self.assertEqual(rows[0]["names"],["Example","Example AG"])
        self.assertEqual(rows[0]["identity_status"],"security_only")

if __name__ == "__main__":
    unittest.main()
