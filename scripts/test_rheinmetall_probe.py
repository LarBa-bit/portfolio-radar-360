import unittest
from rheinmetall_probe import inspect, detail_urls

class TestIndex(unittest.TestCase):
    def test_links(self):
        html='<table><tr><td><a href="/de/ir-data/example/123">x</a><a href="/de/ir-data/example/123?x=1">x</a><a href="https://example.com/de/ir-data/example/456">x</a><a href="/de/ir-data/example/not-id">x</a></td></tr></table>'
        r=inspect(html)
        self.assertEqual((r["tables"],r["rows"],r["detail_links"],r["unique_detail_links"],r["unique_detail_ids"]),(1,1,2,1,1))
    def test_rows(self):
        r=inspect("<table><tr><th>Datum</th><th>Art</th></tr><tr><td>19.12.2026</td><td>Kauf</td></tr><tr><td>31.02.2026</td><td></td></tr></table>")["row_summary"]
        self.assertEqual(r["data_rows"],2)
        self.assertEqual(r["widths"],{"2":2})
        self.assertEqual(r["columns"]["1"]["valid_date"],1)
        self.assertEqual(r["columns"]["2"]["empty"],1)
    def test_interactive_markers(self):
        r=inspect('<script src="/assets/app.js"></script><script src="https://example.com/x.js"></script><table><tr class="clickable"><td><i class="arrow"></i></td></tr></table><div class="pagination"></div>')
        self.assertEqual(r["same_host_script_paths"],["/assets/app.js"])
        self.assertEqual(r["row_classes"],{"clickable":1})
        self.assertEqual(r["icon_classes"],{"arrow":1})
        self.assertEqual(r["pagination_markers"],{"pagination":1})
    def test_embedded_state(self):
        r=inspect('<script>window.__NUXT__={price:123,isin:"example",transactionDate:"example"}</script><script>price=456</script>')["embedded_state"]
        self.assertEqual(r["nuxt_payloads"],1)
        self.assertEqual(r["field_token_mentions"]["price"],1)
        self.assertEqual(r["field_token_mentions"]["isin"],1)
        self.assertEqual(r["assessment"],"lexical_only_not_parsed")
    def test_property_names(self):
        r=inspect('<script>window.__NUXT__={transactionType:"purchase",id:123,"publicationDate":"example",unrelated:"secret"}</script>')["embedded_state"]
        self.assertEqual(r["candidate_property_names"],{"transactionType":1,"id":1,"publicationDate":1})
    def test_url_candidates(self):
        r=inspect('<script>window.__NUXT__=[{url:"/de/ir-data/example/123"},{url:a},{url:"https://example.com/x"}]</script>')["embedded_state"]["url_candidates"]
        self.assertEqual(r["value_shapes"],{"same_host_literal":1,"alias_or_keyword":1,"other_literal":1})
        self.assertEqual(r["same_host_path_shapes"],{"/de/ir-data/[segment]/[segment]":1})
    def test_detail_urls(self):
        html='<script>window.__NUXT__=[{url:"/de/ir-data/example/abc-123"},{url:"/de/ir-data/example/abc-123"},{url:"https://example.com/de/ir-data/example/abc"},{url:"/de/ir-data/example/abc?x=1"},{url:"/de/ir-data/example/../abc"}]</script>'
        self.assertEqual(detail_urls(html),["https://www.rheinmetall.com/de/ir-data/example/abc-123"])
    def test_empty(self):
        self.assertEqual(inspect("<p>empty</p>")["unique_detail_links"],0)

if __name__=="__main__":
    unittest.main()
