import unittest
from opportunity_collect import collect, purchase_value, insider_activity

def data(*items, errors=None):
    return {"items": list(items), "errors": errors or []}

def insider(kind="P", ticker="ABC"):
    return {"company":"Example Inc", "ticker":ticker, "kind":kind,
            "url":"https://www.sec.gov/example", "date":"2026-12-04"}

def headline(title, **extra):
    return dict(title=title, url="https://example.com/news", **extra)

class AdapterTests(unittest.TestCase):
    def test_expanded_mode_and_legacy_rollback(self):
        h = data(headline("Rocket Lab wins $25 million contract"))
        self.assertEqual(collect(h, data(), data())["items"], [])
        expanded = collect(h, data(), data(), event_mode="expanded")
        self.assertEqual(expanded["event_mode"], "expanded")
        self.assertEqual(expanded["items"][0]["score"], 25)
        self.assertEqual(collect(h, data(), data(), event_mode="legacy")["items"], [])

    def test_expanded_mode_excludes_other_actor_and_uncertainty(self):
        for title in ("Rocket Lab's Partner wins $25 million contract",
                      "Rocket Lab Partner wins $25 million contract",
                      "Rocket Lab could win $25 million contract",
                      "Rocket Lab will launch strategic partnership"):
            self.assertEqual(collect(data(headline(title)), data(), data(), event_mode="expanded")["items"], [], title)

    def test_expanded_mode_preserves_direct_existing_hint(self):
        h = data(headline("Siemens erhält Großauftrag"))
        self.assertEqual(collect(h, data(), data(), event_mode="expanded")["items"][0]["score"], 25)

    def test_public_european_issuer(self):
        rows = collect(data(headline("Siemens erhält Großauftrag")), data(), data())["items"]
        self.assertEqual(rows[0]["company_id"], "XETRA:SIE")
        self.assertEqual(rows[0]["score"], 25)

    def test_public_australian_issuer(self):
        rows = collect(data(headline("WiseTech Global wins contract")), data(), data())["items"]
        self.assertEqual(rows[0]["company_id"], "ASX:WTC")

    def test_public_issuer_sec_merge(self):
        issuer = dict(insider(ticker="NVDA"), company="NVIDIA CORP")
        rows = collect(data(headline("NVIDIA wins major contract")), data(issuer), data())["items"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["score"], 40)

    def test_public_ambiguous(self):
        self.assertEqual(collect(data(headline("Siemens and ABB strategic partnership")), data(), data())["items"], [])

    def test_public_speculative(self):
        self.assertEqual(collect(data(headline("Vestas expects major contract")), data(), data())["items"], [])

    def test_public_duplicate(self):
        h = headline("Siemens erhält Großauftrag")
        self.assertEqual(collect(data(h, dict(h, url="https://example.org/news")), data(), data())["items"][0]["score"], 25)

    def test_public_risk(self):
        h = headline("Siemens erhält Großauftrag")
        risk = headline("Siemens Gewinnwarnung", level="high")
        self.assertEqual(collect(data(h), data(), data(risk))["items"][0]["score"], 0)

    def test_purchase_value(self):
        self.assertEqual(purchase_value(dict(insider(), shares="5000", price="12.50")), "62500.00")
    def test_fractional_purchase(self):
        self.assertEqual(purchase_value(dict(insider(), shares="2.5", price="0.12")), "0.300")
    def test_invalid_purchase_value(self):
        for value in (None, "", "NaN", "Infinity", "-1", "0", "abc", "1e999"):
            with self.subTest(value=value):
                self.assertIsNone(purchase_value(dict(insider(), shares="10", price=value)))
                self.assertIsNone(purchase_value(dict(insider(), shares=value, price="10")))
    def test_sale_value(self):
        self.assertIsNone(purchase_value(dict(insider("S"), shares="10", price="20")))
    def test_purchase_metadata(self):
        row=collect(data(),data(dict(insider(), shares="100", price="25")),data())["items"][0]
        evidence=row["positive_reasons"][0]["evidence"]
        self.assertEqual(evidence["purchase_value"], "2500")
        self.assertIsNone(evidence["currency"])
        self.assertEqual(row["score"],15)
    def test_buy(self):
        self.assertEqual(collect(data(),data(insider()),data())["items"][0]["score"],15)
    def test_sale(self):
        self.assertEqual(collect(data(),data(insider("S")),data())["items"],[])
    def test_exact_name(self):
        rows=collect(data(headline("Example Inc: Großauftrag")),data(insider()),data())["items"]
        self.assertEqual(rows[0]["score"],40)
    def test_unknown_name(self):
        self.assertEqual(collect(data(headline("Other Inc: Großauftrag")),data(),data())["items"],[])
    def test_ambiguous_name(self):
        rows=collect(data(headline("Example Inc: Großauftrag")),data(insider("S"),insider("S","XYZ")),data())["items"]
        self.assertEqual(rows,[])
    def test_negation(self):
        rows=collect(data(headline("Example Inc: kein Großauftrag")),data(insider()),data())["items"]
        self.assertEqual(rows[0]["score"],15)
    def test_duplicate(self):
        h=headline("Example Inc: Großauftrag")
        self.assertEqual(collect(data(h,h),data(insider()),data())["items"][0]["score"],40)
    def test_risk(self):
        h=headline("Example Inc: Gewinnwarnung",level="high")
        self.assertEqual(collect(data(),data(insider()),data(h))["items"][0]["score"],0)
    def test_errors(self):
        result=collect(data(errors=["timeout"]),data(),data())
        self.assertEqual(result["errors"]["news"],["timeout"])
    def test_source(self):
        row=collect(data(),data(insider()),data())["items"][0]
        self.assertEqual(row["positive_reasons"][0]["evidence"]["source"],"SEC Form 4")

    def test_without_colon(self):
        rows=collect(data(headline("Example Inc erhält Großauftrag")),data(insider()),data())["items"]
        self.assertEqual(rows[0]["score"],40)
    def test_english(self):
        rows=collect(data(headline("Example Inc wins major contract")),data(insider()),data())["items"]
        self.assertEqual(rows[0]["score"],40)
    def test_english_negative(self):
        rows=collect(data(headline("Example Inc loses major contract")),data(insider()),data())["items"]
        self.assertEqual(rows[0]["score"],15)
    def test_two_issuers(self):
        other=dict(insider("S","XYZ"),company="Other Corp")
        rows=collect(data(headline("Example Inc and Other Corp strategic partnership")),data(insider(),other),data())["items"]
        self.assertEqual(rows[0]["score"],15)
    def test_legal_suffix_alias(self):
        issuer=dict(insider(),company="Example Robotics Corp")
        rows=collect(data(headline("Example Robotics wins major contract")),data(issuer),data())["items"]
        self.assertEqual(rows[0]["score"],40)

    def test_activity(self):
        from datetime import date
        today = date(2026,12,5)
        a = dict(insider(), owner="Jane Doe", role="CEO")
        b = dict(a, owner=" jane  DOE ", shares="200")
        c = dict(a, date="2026-12-01", url="https://www.sec.gov/second")
        d = dict(a, owner="John Doe", role="CFO", url="https://www.sec.gov/third")
        row = insider_activity([a,b,c,d], today)["ABC"]
        self.assertEqual(row["buyer_count"],2)
        self.assertEqual(row["filing_count"],3)
        self.assertEqual(row["repeat_buyer_count"],1)
        self.assertTrue(row["cluster_within_7_days"])
        self.assertEqual(row["buyers"][0]["roles"],["CEO"])

    def test_activity_single_filing(self):
        from datetime import date
        a = dict(insider(), owner="Jane Doe")
        row = insider_activity([a,dict(a,date="2026-12-01")],date(2026,12,5))["ABC"]
        self.assertEqual(row["repeat_buyer_count"],0)
        self.assertEqual(row["filing_count"],1)

    def test_activity_exclusions(self):
        from datetime import date
        a = dict(insider(),owner="Jane Doe")
        rows = [dict(a,kind="S"),dict(a,date="2026-11-05"),dict(a,date="2026-12-06"),dict(a,owner=""),dict(a,date="bad")]
        self.assertEqual(insider_activity(rows,date(2026,12,5)),{})

    def test_activity_no_cluster(self):
        from datetime import date
        a = dict(insider(),owner="Jane Doe")
        b = dict(a,owner="John Doe",date="2026-11-20")
        self.assertFalse(insider_activity([a,b],date(2026,12,5))["ABC"]["cluster_within_7_days"])

    def test_activity_scoring_integration(self):
        from datetime import datetime, timezone, timedelta
        today=datetime.now(timezone.utc).date()
        a=dict(insider(),owner="Jane Doe",role="CEO",date=today.isoformat())
        b=dict(a,owner="John Doe",role="Director",url="https://www.sec.gov/second")
        c=dict(a,date=(today-timedelta(days=1)).isoformat(),url="https://www.sec.gov/third")
        row=collect(data(),data(a,b,c),data())["items"][0]
        self.assertEqual(row["score"],35)
        self.assertEqual(row["positive_reasons"][0]["breakdown"],{"base":15,"executive":5,"repeat":5,"cluster":10})

    def test_expanded_positive_headlines(self):
        cases = [
            ("Siemens sichert sich einen Auftrag", 25),
            ("Siemens secures a multi-year contract", 25),
            ("Siemens erhält staatliche Fördermittel", 25),
            ("Siemens receives a federal grant", 25),
            ("Siemens steigert den Umsatz", 20),
            ("Siemens reports record revenue", 20),
            ("Siemens eröffnet ein neues Werk", 20),
            ("Siemens opens a new factory", 20),
            ("Siemens erhält ein Patent", 15),
            ("Siemens unveils a new technology", 15),
            ("Siemens schließt die Übernahme ab", 10),
            ("Siemens acquires a majority stake", 10),
            ("Siemens vereinbart eine Partnerschaft", 10),
            ("Siemens forms a partnership", 10),
        ]
        for title, score in cases:
            with self.subTest(title=title):
                rows = collect(data(headline(title)), data(), data())["items"]
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["score"], score)

    def test_expanded_negative_headlines(self):
        for title in (
            "Siemens erhält keinen Auftrag",
            "Siemens erhält nicht das neue Produkt",
            "Siemens reportedly secures a contract",
            "Siemens considers a strategic partnership",
            "Siemens plans new product launch",
            "Siemens warns of slower revenue growth",
            "Siemens verhandelt über Großauftrag",
            "Siemens Gewinnwarnung trotz Umsatzwachstum",
        ):
            with self.subTest(title=title):
                self.assertEqual(collect(data(headline(title)), data(), data())["items"], [])

    def test_explicit_recipient(self):
        for title, ticker, score in (
            ("Millionenauftrag für Siemens", "XETRA:SIE", 25),
            ("Neues Patent für ASML erteilt", "ASML", 15),
            ("US-Regierung vergibt Großauftrag an Rocket Lab", "RKLB", 25),
            ("Staatliche Förderung für Vestas bewilligt", "CPH:VWS", 25),
            ("Major contract awarded to Siemens", "XETRA:SIE", 25),
            ("New patent granted to ASML", "ASML", 15),
            ("Rekordumsatz bei Siemens", "XETRA:SIE", 20),
            ("Record profit at NVIDIA", "NVDA", 20),
        ):
            with self.subTest(title=title):
                result = collect(data(headline(title)), data(), data())
                self.assertEqual(len(result["items"]), 1)
                self.assertEqual(result["items"][0]["company_id"], ticker)
                self.assertEqual(result["items"][0]["score"], score)
                self.assertEqual(result["diagnostics"]["news"]["recipient_matched"], 1)

    def test_recipient_rejections(self):
        for title in (
            "Millionenauftrag für Siemens und ABB",
            "Möglicher Millionenauftrag für Siemens",
            "Millionenauftrag für Siemens geplant",
            "Kein Millionenauftrag für Siemens",
            "Großauftrag für Konkurrenten von Siemens",
            "Major contract awarded to competitor of Siemens",
            "Neues Patent für ASML abgelehnt",
            "Analyst spricht über Umsatzwachstum bei Siemens",
        ):
            with self.subTest(title=title):
                self.assertEqual(collect(data(headline(title)), data(), data())["items"], [])

    def test_recipient_risk_unchanged(self):
        result = collect(data(), data(), data(headline("Millionenauftrag für Siemens", level="high")))
        self.assertEqual(result["diagnostics"]["risk"]["not_leading"], 1)
        self.assertEqual(result["diagnostics"]["risk"]["recipient_matched"], 0)

    def test_rejected_samples_categories(self):
        samples = {}
        news = data(headline("Siemens heute im Fokus"), headline("Blick auf Siemens"),
                    headline("Siemens expects major contract"), headline("Siemens wins major contract"))
        result = collect(news, data(), data(headline("Blick auf Siemens", level="low")), rejected_samples=samples)
        self.assertEqual(set(samples), {"no_rule", "not_leading", "negative_filter"})
        self.assertEqual(samples["no_rule"][0]["title"], "Siemens heute im Fokus")
        self.assertEqual(len(samples["not_leading"]), 1)
        self.assertEqual(result["items"], collect(news, data(), data(headline("Blick auf Siemens", level="low")))["items"])
        self.assertNotIn("rejected_samples", result)

    def test_rejected_samples_limit_and_duplicates(self):
        samples = {}
        h = headline("Siemens im Fokus 0")
        news = data(h, h, *(headline(f"Siemens im Fokus {i}") for i in range(1, 30)))
        result = collect(news, data(), data(), rejected_samples=samples)
        self.assertEqual(len(samples["no_rule"]), 20)
        self.assertEqual(len({row["title"] for row in samples["no_rule"]}), 20)
        self.assertEqual(result["diagnostics"]["news"]["no_rule"], 31)

    def test_research_opportunities(self):
        for title, score in (
            ("Siemens selected for the UK national quantum computing program", 25),
            ("Siemens selected to lead a UK Government quantum computing consortium", 25),
            ("Siemens erhält einen Forschungsauftrag", 25),
            ("Siemens für ein staatliches Forschungsprogramm ausgewählt", 25),
            ("Siemens achieves a key technological milestone", 15),
            ("Siemens vereinbart eine Forschungskooperation", 10),
        ):
            with self.subTest(title=title):
                rows = collect(data(headline(title)), data(), data())["items"]
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["score"], score)

    def test_research_rejections(self):
        for title in (
            "Siemens could be selected for a national quantum program",
            "Siemens reportedly selected for a national quantum program",
            "Siemens selected for a national quantum program but grant withdrawn",
            "Siemens and ABB selected for a national quantum program",
            "Analyst predicts Siemens achieves a technological milestone",
            "Unknown Research Corp wins research contract",
        ):
            with self.subTest(title=title):
                self.assertEqual(collect(data(headline(title)), data(), data())["items"], [])

    def test_event_comparison_does_not_change_results(self):
        from opportunity_event_shadow import Comparison
        sample=data(headline("Siemens wins $25 million government contract"),
                    headline("Siemens: Umsatzwachstum im Fokus"),
                    headline("Siemens raises full-year revenue guidance"))
        comparison=Comparison()
        old=collect(sample,data(),data())
        new=collect(sample,data(),data(),event_comparison=comparison)
        self.assertEqual(old["items"],new["items"])
        self.assertEqual(old["diagnostics"],new["diagnostics"])
        counts=comparison.summary()["counts"]
        self.assertEqual(counts["identity_matched_headlines"],3)
        self.assertGreaterEqual(counts["new_only"],1)
        self.assertEqual(counts["old_only"],1)

if __name__ == "__main__":
    unittest.main(verbosity=2)
