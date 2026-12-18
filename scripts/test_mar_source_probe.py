import unittest
from mar_source_probe import inspect, structure, extract_blocks, split_diagnostics, normalize_candidate, valid_isin, publication_diagnostic, transaction_category, type_diagnostics, financial_fields, financial_structure, financial_groups, group_summary, reconciliation, exception_diagnostics, volume_number, volume_interpretation, boundary_diagnostics, markup_boundary_diagnostics, prepare_notice_candidates, preparation_summary

class TestProbe(unittest.TestCase):
    def test_visible(self):
        html="<p>Date of the transaction: 2026-01-01</p><p>Surname, name: Example</p><p>Type of transaction: Disposal</p><p>Volume of transaction: 100 Euro</p><p>Date of publication: 2026-01-02</p><p>DE0006231004</p>"
        self.assertEqual(inspect(html)["status"],"fields_visible")
    def test_structure(self):
        r=structure('<div class="notice"><table><tr><td>Date of the transaction</td><td>2026-01-01</td></tr></table></div><script>Date of the transaction</script>')
        self.assertEqual(r["counts"]["Date of the transaction"],1)
        self.assertIn(("div","notice"),r["samples"][0]["ancestors"])
    def test_blocks(self):
        notice="<p>Date of the transaction: 2026-01-01</p><p>Surname, name: Example</p><p>Type of transaction: Sale</p><p>Date of publication: 2026-01-02</p>"
        wrap=lambda s: '<div class="cmp-text richtext"><div>'+s+'</div></div>'
        r=extract_blocks(wrap(notice)*2+wrap(notice*2)+wrap("<p>Type of transaction</p>"))
        self.assertEqual(r["candidate_blocks"],4)
        self.assertEqual(r["unique_candidate_blocks"],1)
        self.assertEqual(r["exact_text_duplicates"],1)
        self.assertEqual(r["ambiguous_blocks"],2)
    def test_cycles(self):
        notice="<p>Date of the transaction: 2026-01-01</p><p>Surname, name: Example</p><p>Type of transaction: Sale</p><p>Date of publication: 2026-01-02</p>"
        wrap=lambda s: '<div class="cmp-text">'+s+'</div>'
        r=split_diagnostics(wrap(notice*2)+wrap(notice+"<p>Surname, name</p>"))
        self.assertEqual(r["cycle_candidates"],2)
        self.assertEqual(r["exact_segment_duplicates"],1)
        self.assertEqual(r["rejected_containers"],1)
    def test_normalization(self):
        r=normalize_candidate("Date of the transaction: 01.12.2026 ISIN: DE0006231004 Date of publication: 2026-12-02")
        self.assertEqual(r["transaction_date"],"2026-12-01")
        self.assertEqual(r["publication_date"],"2026-12-02")
        self.assertEqual(r["isin"],"DE0006231004")
        r=normalize_candidate("Date of the transaction: 31.02.2026 DE0006231004 US0378331005")
        self.assertIsNone(r["transaction_date"])
        self.assertIsNone(r["isin"])
        self.assertIsNone(r["publication_date"])
    def test_checksum_and_dates(self):
        self.assertTrue(valid_isin("DE0006231004"))
        self.assertTrue(valid_isin("US0378331005"))
        self.assertFalse(valid_isin("DE0006231005"))
        r=normalize_candidate("Date of publication – 2. 12. 2026 DE0006231005")
        self.assertEqual(r["publication_date"],"2026-12-02")
        self.assertIsNone(r["isin"])
    def test_publication_diagnostic(self):
        r=publication_diagnostic("Date of publication on website: 2026-12-02 Example")
        self.assertIn("2026 - 12 - 02",r)
        self.assertNotIn("Example",r)
    def test_extended_publication(self):
        r=normalize_candidate("Date of publication on the company investor website: 2026-12-03")
        self.assertEqual(r["publication_date"],"2026-12-03")
        r=normalize_candidate("Date of publication on the company investor website: 2026-02-31")
        self.assertIsNone(r["publication_date"])
        r=normalize_candidate("Date of publication unrelated text: 2026-12-03")
        self.assertIsNone(r["publication_date"])
    def test_transaction_category(self):
        for value,expected in [("Purchase","purchase"),("Sale","sale"),("Disposal","disposal_unspecified"),("Acquisition","acquisition_unspecified"),("Sale to cover taxes","tax_related"),("Exercise of options","option_exercise"),("Gift","gift_or_transfer"),("Grant of shares","equity_compensation"),("Sale with unknown conditions","unknown")]:
            self.assertEqual(transaction_category("Type of transaction: "+value+" Volume of transaction: 100"),expected)
        self.assertEqual(transaction_category("Sale elsewhere Date of publication: 2026-01-02"),"unknown")
    def test_contextual_types(self):
        for value,expected in [("Sale","sale"),("Purchase","purchase"),("Sale of shares as part of the performance share plan to cover tax and duties","tax_related"),("Purchase of shares through the exercise of stock options","option_exercise"),("Transfer of shares as part of the performance share plan","plan_transfer"),("Sale of shares for unknown reasons","unknown")]:
            self.assertEqual(transaction_category("Type of transaction: "+value+" Price (EUR): 12.50 Volume of transaction: 100"),expected)
    def test_type_diagnostics(self):
        rows=[{"raw_segment":"Type of transaction: Sale Example 123 Volume of transaction"}]*2
        r=type_diagnostics(rows)
        self.assertEqual(r["distinct_shapes"],1)
        self.assertEqual(r["examples"][0]["count"],2)
        self.assertIn("sale",r["examples"][0]["shape"])
        self.assertNotIn("Example",r["examples"][0]["shape"])
        self.assertNotIn("123",r["examples"][0]["shape"])
    def test_financial_fields(self):
        r=financial_fields("Price (EUR): 12.50 No. of units: 1,000 Volume of transaction: 12,500.00")
        self.assertEqual(r["currency"],"EUR")
        self.assertEqual(r["units"],1000)
        self.assertEqual(r["arithmetic_status"],"numeric_match")
        r=financial_fields("Price (EUR): 12.50 No. of units: 100 Volume of transaction: 10")
        self.assertEqual(r["arithmetic_status"],"numeric_difference")
        r=financial_fields("Price (EUR): 12.50 Volume of transaction: 10 Volume of transaction: 20")
        self.assertIsNone(r["volume"])
        self.assertEqual(r["arithmetic_status"],"not_comparable")
        self.assertIsNone(financial_fields("Price (EUR): 12,50")["price"])
    def test_currency_and_transfer_variants(self):
        for label in ("EUR","Euro","€"):
            self.assertEqual(financial_fields("Price ("+label+"): 12.50")["currency"],"EUR")
        self.assertIsNone(financial_fields("Price (XYZ): 12.50")["price"])
        self.assertEqual(transaction_category("Type of transaction: Transfer of shares as part of a scheme Price (Euro): 12.50"),"share_transfer_unspecified")
        self.assertEqual(transaction_category("Type of transaction: Sale of the shares received as part of a scheme, required to cover tax and duties Price (Euro): 12.50"),"tax_related")
    def test_financial_structure(self):
        rows=[{"raw_segment":"Price (per share): 12.50 EUR No. of units: 100 Volume of transaction: 1250 Price (per share): 13.00 EUR Example"}]
        r=financial_structure(rows)
        self.assertIn("per share",r["price_shapes"][0]["shape"])
        self.assertIn("eur",r["price_shapes"][0]["shape"])
        self.assertNotIn("12",str(r))
        self.assertNotIn("Example",str(r))
        self.assertEqual(r["field_sequences"][0]["shape"].count("price"),2)
    def test_price_each(self):
        r=financial_fields("Price (each): 32.50 Euro No. of units: 1,000 Volume of transaction: 32,500.00 Euro")
        self.assertEqual(r["currency"],"EUR")
        self.assertEqual(r["arithmetic_status"],"numeric_match")
        r=financial_fields("Price (each): 32.50 Euro Price (each): unavailable No. of units: 100 Volume of transaction: 3250")
        self.assertIsNone(r["price"])
        self.assertIn("price",r["multiple_fields"])
        self.assertEqual(r["arithmetic_status"],"not_comparable")
        self.assertIsNone(financial_fields("Price (each): 32,50 Euro")["price"])
    def test_financial_groups(self):
        segment="Price (each): 10.00 Euro No. of units: 100 Volume of transaction: 1000 Euro Price (each): 10.00 Euro Aggregated No. of units: 100 Volume of transaction: 1000 Euro"
        groups=financial_groups(segment)
        self.assertEqual(len(groups),2)
        self.assertFalse(groups[0]["aggregate_marker"])
        self.assertTrue(groups[1]["aggregate_marker"])
        self.assertEqual(group_summary([{"raw_segment":segment}])["arithmetic"]["numeric_match"],2)
        self.assertEqual(group_summary([{"raw_segment":segment}])["assessment"],"candidate_groups_only_no_summing")
    def test_reconciliation(self):
        segment="Price (each): 10.00 Euro No. of units: 100 Volume of transaction: 1000 Euro Price (each): 10.00 Euro Aggregated No. of units: 100 Volume of transaction: 1000 Euro"
        self.assertEqual(reconciliation(segment)["aggregate_status"],"numeric_match")
        self.assertEqual(reconciliation(segment.replace("1000 Euro","1000"))["aggregate_status"],"incomplete_or_currency_unverified")
        self.assertEqual(reconciliation(segment.replace("Aggregated No. of units: 100","Aggregated No. of units: 200"))["aggregate_status"],"numeric_difference")
        r=reconciliation("Price (each): 10.00 Euro No. of units: 100 Volume of transaction: 1000.20 Euro")
        self.assertEqual(r["rounding"]["within_display_precision"],1)
    def test_exception_diagnostics(self):
        r=exception_diagnostics([{"raw_segment":"Price (each): 10.00 Euro No. of units: 100 Volume of transaction: not available Example"}])
        self.assertEqual(sum(r["missing_volume_shapes"].values()),1)
        self.assertIn("not available",str(r))
        self.assertNotIn("Example",str(r))
        segment="Price (each): 10.00 Euro No. of units: 100 Volume of transaction: 1000 Euro Price (each): 10.00 Euro Aggregated No. of units: 200 Volume of transaction: 1000 Euro"
        self.assertEqual(exception_diagnostics([{"raw_segment":segment}])["aggregate_differences"],[{"units_match":False,"volume_match":True,"detail_count":1}])
    def test_volume_number(self):
        from decimal import Decimal
        self.assertEqual(volume_number("12.500,50"),Decimal("12500.50"))
        self.assertEqual(volume_number("12,500.50"),Decimal("12500.50"))
        self.assertIsNone(volume_number("12,500,50"))
        self.assertIsNone(volume_number("12,50"))
        segment="Price (each): 12.50 Euro No. of units: 1,000 Volume of transaction: 12.500,00 Euro"
        self.assertEqual(financial_fields(segment)["arithmetic_status"],"numeric_match")
        self.assertEqual(reconciliation(segment)["volume_currency_explicit"],1)
    def test_missing_volume_digit_shapes(self):
        rows=[{"raw_segment":"Price (each): 10.00 Euro No. of units: 100 Volume of transaction: 12,345,67 Euro"},{"raw_segment":"Price (each): 10.00 Euro No. of units: 100 Volume of transaction: 1234,56.78 Euro"}]
        r=exception_diagnostics(rows)
        self.assertEqual(r["missing_volume_digit_shapes"],{"D2,D3,D2":1,"D4,D2.D2":1})
        self.assertNotIn("345",str(r))
    def test_volume_interpretation(self):
        segment="Price (each): 12.34 Euro No. of units: 100 Volume of transaction: 1,234,00 Euro"
        fields=financial_fields(segment)
        self.assertIsNone(fields["volume"])
        self.assertEqual(volume_interpretation(segment,fields),"candidate_numeric_match")
        for value,status in [("1,234,20 Euro","candidate_within_display_precision"),("1,235,00 Euro","candidate_outside_display_precision"),("1,234,00 USD","currency_unverified"),("1,23.00 Euro","unsupported_format")]:
            s=segment.replace("1,234,00 Euro",value)
            self.assertEqual(volume_interpretation(s,financial_fields(s)),status)
        self.assertIsNone(fields["volume"])
    def test_boundary_diagnostics(self):
        r=boundary_diagnostics(["Example Date of the transaction: 2026-01-01 Date of publication: 2026-01-02 Date of the transaction: 2026-02-01"])
        self.assertEqual(r["internal_edge_count"],1)
        self.assertEqual(r["container_prefixes"],[{"shape":"[word]","count":1}])
        self.assertNotIn("Example",str(r))
        self.assertNotIn("2026",str(r))
    def test_markup_boundary_diagnostics(self):
        html='<div class="cmp-text"><p>Date of the transaction: 2026-01-01</p><p>Date of publication: 2026-01-02</p><p>Example</p><p>Date of the transaction: 2026-02-01</p></div>'
        r=markup_boundary_diagnostics(html)
        self.assertEqual(r["edge_counts"],{"extra_text_after_date|line_breaks=2":1})
        self.assertNotIn("Example",str(r))
    def test_prepare_notice_candidates(self):
        base="Date of the transaction: 2026-01-01 ISIN: DE0006231004 Date of publication: 2026-01-02"
        extra=base+" Additional context"
        rows=prepare_notice_candidates([base,extra,base])
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]["status"],"structured_candidate")
        self.assertEqual(rows[1]["status"],"review_required")
        self.assertEqual(rows[1]["trailing_context"],"Additional context")
        self.assertEqual(rows[1]["raw_segment"],extra)
        self.assertNotEqual(rows[0]["candidate_id"],rows[1]["candidate_id"])
        self.assertEqual(rows[0]["candidate_id"],prepare_notice_candidates([base])[0]["candidate_id"])
        self.assertEqual(preparation_summary([base,extra])["review_required"],1)
        self.assertEqual(prepare_notice_candidates([base.replace("01-02","01-023")])[0]["status"],"review_required")
    def test_strict_numeric_boundaries(self):
        base="Price (EUR): 12.50 No. of units: 100 Volume of transaction: 1250 Euro"
        self.assertEqual(financial_fields(base)["arithmetic_status"],"numeric_match")
        for field,original in [("price","12.50"),("units","100"),("volume","1250")]:
            for invalid in ("1 234","12abc","12/3","12,34","12.3.4"):
                with self.subTest(field=field,invalid=invalid):
                    self.assertIsNone(financial_fields(base.replace(original,invalid))[field])
    def test_hidden(self):
        self.assertEqual(inspect("<script>DE0006231004</script>")["isin_mentions"],0)
        self.assertEqual(inspect("<p>Access denied</p>")["status"],"fields_missing")

if __name__=="__main__":
    unittest.main()
