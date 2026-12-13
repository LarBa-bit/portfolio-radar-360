import sqlite3
import unittest
from security_master import join_security

class TestSecurityMaster(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("CREATE TABLE mapping(isin TEXT, lei TEXT, PRIMARY KEY(isin,lei))")
        self.summary = {"isin": "sample", "category": "etp", "status": "subtype_unverified", "listings": []}

    def test_unique(self):
        self.db.execute("INSERT INTO mapping VALUES (?,?)", ("sample", "LEI1"))
        result = join_security(self.db, self.summary)
        self.assertEqual(result["issuer_lei"], "LEI1")
        self.assertEqual(result["issuer_mapping_status"], "unique")

    def test_ambiguous(self):
        self.db.executemany("INSERT INTO mapping VALUES (?,?)", [("sample", "LEI1"), ("sample", "LEI2")])
        result = join_security(self.db, self.summary)
        self.assertIsNone(result["issuer_lei"])
        self.assertEqual(result["issuer_mapping_status"], "ambiguous")

    def test_missing(self):
        result = join_security(self.db, self.summary)
        self.assertIsNone(result["issuer_lei"])
        self.assertEqual(result["issuer_mapping_status"], "missing")

    def test_preserve_classification(self):
        result = join_security(self.db, self.summary)
        for key, value in self.summary.items():
            self.assertEqual(result[key], value)
        self.assertEqual(result["sources"]["classification"], "OpenFIGI")
        self.assertEqual(result["sources"]["issuer_mapping"], "GLEIF")
        self.assertTrue(result["retrieved_at"].endswith("+00:00"))

if __name__ == "__main__":
    unittest.main()
