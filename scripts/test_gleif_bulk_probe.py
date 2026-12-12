import unittest
from gleif_bulk_probe import parse

class BulkTests(unittest.TestCase):
    def payload(self):
        return {"data":{"type":"lei2","publish_date":"2026-12-12","full_file":{"csv":{"format":"csv","record_count":100,"size":200,"url":"https://goldencopy.gleif.org/example.zip"}}}}
    def test_valid(self):
        self.assertEqual(parse(self.payload())["record_count"],100)
    def test_invalid_size(self):
        p=self.payload()
        p["data"]["full_file"]["csv"]["size"]=0
        with self.assertRaises(ValueError):
            parse(p)
    def test_invalid_host(self):
        p=self.payload()
        p["data"]["full_file"]["csv"]["url"]="https://example.com/file.zip"
        with self.assertRaises(ValueError):
            parse(p)

if __name__=="__main__":
    unittest.main()
