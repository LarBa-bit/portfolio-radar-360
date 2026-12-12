import io
import unittest
from gleif_probe import summarize

class ProbeTests(unittest.TestCase):
    def test_coverage(self):
        data="ISIN,LEI\nA,"+"A"*20+"\nB,"+"B"*20+"\nB,"+"C"*20+"\n"
        result=summarize(io.StringIO(data),{"A","B","C"})
        self.assertEqual((result["matched"],result["ambiguous"],result["missing"]),(1,1,1))
    def test_duplicate(self):
        row="A,"+"A"*20+"\n"
        self.assertEqual(summarize(io.StringIO("ISIN,LEI\n"+row+row),{"A"})["matched"],1)
    def test_header(self):
        with self.assertRaises(ValueError):
            summarize(io.StringIO("unknown\nA\n"),{"A"})

if __name__ == "__main__":
    unittest.main()
