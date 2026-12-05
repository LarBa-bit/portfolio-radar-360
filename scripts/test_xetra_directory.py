import unittest
from xetra_directory import parse, merge

class XetraTests(unittest.TestCase):
    def test_filter(self):
        header = "Product Status;Instrument Status;Instrument;ISIN;Instrument Type;MIC Code\n"
        row = "Active;Active;Example Robotics SE;DE0001234567;CS;XETR\n"
        raw = header + row + row + row.replace(";CS;", ";ETF;") + row.replace("Active;", "Inactive;", 1)
        self.assertEqual(len(parse(raw.encode())), 1)
    def test_bad_header(self):
        with self.assertRaises(ValueError):
            parse(b"invalid")
    def test_merge(self):
        aliases, names = {}, {}
        self.assertEqual(merge([{"isin":"DE0001234567","name":"Example Robotics SE"}], aliases, names), 1)
        self.assertEqual(aliases["example robotics"], {"ISIN:DE0001234567"})
    def test_collision(self):
        aliases = {"example robotics": {"EXR"}}
        self.assertEqual(merge([{"isin":"DE0001234567","name":"Example Robotics SE"}], aliases, {}), 0)
    def test_multiple_classes(self):
        rows = [{"isin":i,"name":"Example Robotics SE"} for i in ("DE0001234567","DE0001234568")]
        self.assertEqual(merge(rows, {}, {}), 0)

if __name__ == "__main__":
    unittest.main(verbosity=2)
