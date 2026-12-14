import unittest
from mar_source_probe import inspect

class TestProbe(unittest.TestCase):
    def test_visible(self):
        html="<p>Date of the transaction: 2026-01-01</p><p>Surname, name: Example</p><p>Type of transaction: Disposal</p><p>Volume of transaction: 100 Euro</p><p>Date of publication: 2026-01-02</p><p>DE0006231004</p>"
        self.assertEqual(inspect(html)["status"],"fields_visible")
    def test_hidden(self):
        self.assertEqual(inspect("<script>DE0006231004</script>")["isin_mentions"],0)
        self.assertEqual(inspect("<p>Access denied</p>")["status"],"fields_missing")

if __name__=="__main__":
    unittest.main()
