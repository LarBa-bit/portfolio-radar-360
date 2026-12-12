import unittest
from company_directory import build, reconcile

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

    def test_history(self):
        old = build([{"isin":str(i),"name":"Example"} for i in range(20)])
        prev = reconcile(old,None,{},"first")
        self.assertEqual(prev["status"],"ok")
        cached = reconcile([],"offline",prev,"second")
        self.assertEqual((cached["status"],cached["last_success"],cached["securities"]),("cached","first",old))
        self.assertEqual(reconcile([],None,{},"first")["status"],"unavailable")
        small = reconcile(old[:-1],None,prev,"second")
        self.assertEqual(small["status"],"ok")
        self.assertEqual(len(small["removed"]),1)
        large = reconcile(old[:-2],None,prev,"second")
        self.assertEqual(large["status"],"quarantined")
        self.assertEqual(large["securities"],old)
        self.assertEqual(large["last_success"],"first")
        added = reconcile(old+build([{"isin":"new","name":"New"}]),None,prev,"second")
        self.assertEqual(added["added"],["new"])

if __name__ == "__main__":
    unittest.main()
