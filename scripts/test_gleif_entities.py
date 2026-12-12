import unittest
from gleif_entities import parse, reconcile

class EntityTests(unittest.TestCase):
    def payload(self):
        return {"data":{"id":"A","attributes":{"entity":{"legalName":{"name":"Example AG"},"legalAddress":{"country":"DE"}}}}}
    def test_parse(self):
        self.assertEqual(parse(self.payload(),"A")["country"],"DE")
    def test_mismatch(self):
        with self.assertRaises(ValueError):
            parse(self.payload(),"B")
    def test_empty_name(self):
        p=self.payload()
        p["data"]["attributes"]["entity"]["legalName"]["name"]=" "
        with self.assertRaises(ValueError):
            parse(p,"A")
    def test_cache(self):
        old=reconcile({},[{"lei":"A","name":"Example"}],"old")
        self.assertEqual(reconcile(old,[],"new"),old)
    def test_refresh(self):
        old=reconcile({},[{"lei":"A","name":"Example"}],"old")
        new=reconcile(old,[{"lei":"A","name":"Updated"}],"new")
        self.assertEqual(new["A"]["fetched_at"],"new")
        self.assertEqual(new["A"]["name"],"Updated")

if __name__=="__main__":
    unittest.main()
