import unittest,io,zipfile
from gkg_pilot import archive_url,analyze,previous_archive,download_archive,HOST
from urllib.error import HTTPError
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
    def test_previous_midnight(self):
        self.assertEqual(previous_archive(HOST+"20261206000000.gkg.csv.zip"),HOST+"20261205234500.gkg.csv.zip")
    def test_fallback(self):
        calls=[]
        def fetcher(url,limit):
            calls.append(url)
            if len(calls)==1: raise HTTPError(url,404,"missing",{},None)
            return b"zip"
        url=HOST+"20261206120000.gkg.csv.zip"
        self.assertEqual(download_archive(url,fetcher),(previous_archive(url),b"zip"))
        self.assertEqual(len(calls),2)
    def test_no_retry_429(self):
        calls=[]
        def fetcher(url,limit):
            calls.append(url)
            raise HTTPError(url,429,"limited",{},None)
        with self.assertRaises(HTTPError): download_archive(HOST+"20261206120000.gkg.csv.zip",fetcher)
        self.assertEqual(len(calls),1)
    def test_two_missing(self):
        calls=[]
        def fetcher(url,limit):
            calls.append(url)
            raise HTTPError(url,404,"missing",{},None)
        with self.assertRaises(HTTPError): download_archive(HOST+"20261206120000.gkg.csv.zip",fetcher)
        self.assertEqual(len(calls),2)
if __name__=="__main__": unittest.main(verbosity=2)
