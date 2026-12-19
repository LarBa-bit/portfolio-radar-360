import unittest
from rheinmetall_probe import inspect

class TestIndex(unittest.TestCase):
    def test_links(self):
        html='<table><tr><td><a href="/de/ir-data/example/123">x</a><a href="/de/ir-data/example/123?x=1">x</a><a href="https://example.com/de/ir-data/example/456">x</a><a href="/de/ir-data/example/not-id">x</a></td></tr></table>'
        r=inspect(html)
        self.assertEqual((r["tables"],r["rows"],r["detail_links"],r["unique_detail_links"],r["unique_detail_ids"]),(1,1,2,1,1))
    def test_empty(self):
        self.assertEqual(inspect("<p>empty</p>")["unique_detail_links"],0)

if __name__=="__main__":
    unittest.main()
