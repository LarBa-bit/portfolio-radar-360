import unittest,io,zipfile
from gkg_pilot import archive_url,analyze
def archive(names):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w") as z:
        f=[""]*27;f[13]=names
        z.writestr("test.gkg.csv","\t".join(f)+"\n")
    return b.getvalue()
class Tests(unittest.TestCase):
    def test_manifest(self): self.assertTrue(archive_url("100 abc http://data.gdeltproject.org/gdeltv2/20261206120000.gkg.csv.zip").startswith("https://"))
    def test_size(self):
        with self.assertRaises(ValueError): archive_url("10000001 abc http://data.gdeltproject.org/gdeltv2/20261206120000.gkg.csv.zip")
    def test_host(self):
        with self.assertRaises(ValueError): archive_url("100 abc https://evil.invalid/20261206120000.gkg.csv.zip")
    def test_exact(self): self.assertEqual(analyze(archive("Siemens;SAP;SAP;ABBOTT"))["organization_matches"],{"Siemens":1,"SAP":1})
    def test_empty(self): self.assertEqual(analyze(archive("Other"))["matched_companies"],0)
if __name__=="__main__": unittest.main(verbosity=2)
