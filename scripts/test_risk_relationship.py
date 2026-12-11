import unittest
from risk_relationship import classify_relationship as classify, annotate
class Tests(unittest.TestCase):
    def test_indirect(self):
        r=classify("Siemens: Drastische Gewinnwarnung von Hexagon belastet die Aktie")
        self.assertEqual((r["relationship"],r["subject"],r["actor"]),("indirect","Siemens","Hexagon"))
    def test_direct(self): self.assertEqual(classify("Firma meldet eine Gewinnwarnung")["relationship"],"direct")
    def test_english(self): self.assertEqual(classify("Acme Inc. issues a profit warning")["relationship"],"direct")
    def test_sector(self): self.assertEqual(classify("Branchenweit Lieferengpässe")["relationship"],"sector")
    def test_ambiguous(self): self.assertEqual(classify("Siemens: Gewinnwarnung")["relationship"],"unclear")
    def test_negated(self): self.assertEqual(classify("Firma meldet keine Gewinnwarnung")["relationship"],"unclear")
    def test_question(self): self.assertEqual(classify("Firma meldet Gewinnwarnung?")["relationship"],"unclear")
    def test_same(self): self.assertEqual(classify("Firma: Gewinnwarnung von Firma belastet die Aktie")["relationship"],"unclear")
    def test_multiple(self): self.assertEqual(classify("Firma und Partner melden Gewinnwarnung")["relationship"],"unclear")
    def test_baseline(self):
        data={"items":[{"title":"Firma meldet Gewinnwarnung","level":"high"}]}
        r=annotate(data)
        self.assertEqual(r["items"][0]["level"],"high")
        self.assertNotIn("relationship",data["items"][0])
    def test_expanded_direct(self):
        for title in ["Firma beantragt Insolvenz","Firma meldet Bilanzprobleme","Firma senkt die Umsatzprognose","Firma verliert einen Großauftrag","Firma meldet Produktionsstopp","Firma meldet Finanzierungsschwierigkeiten","Acme faces regulatory investigation","Acme files for bankruptcy"]:
            with self.subTest(title=title): self.assertEqual(classify(title)["relationship"],"direct")
    def test_expanded_indirect(self):
        for title in ["Firma: Insolvenz von Partner belastet die Aktie","Firma: Produktionsstopp bei Zulieferer trifft die Aktie"]:
            with self.subTest(title=title): self.assertEqual(classify(title)["relationship"],"indirect")
    def test_analyst_context(self):
        r=annotate({"items":[{"title":"Firma: Gewinnwarnung - Kursziel sinkt - Aktienanalyse"}]})["items"][0]
        self.assertEqual(r["source_hint"],"analyst_context")
        self.assertEqual(r["relationship"],"unclear")
    def test_uncertain_expanded(self):
        self.assertEqual(classify("Firma könnte Insolvenz beantragen")["relationship"],"unclear")
    def test_multiple_expanded(self):
        self.assertEqual(classify("Firma und Partner meldet Produktionsstopp")["relationship"],"unclear")
    def test_diagnostic_reasons(self):
        for title,reason in [(None,"invalid_title"),("Firma meldet Gewinnwarnung?","uncertainty_or_negation"),("Firma: Gewinnwarnung von Firma belastet die Aktie","ambiguous_third_party_names"),("Firma und Partner meldet Produktionsstopp","ambiguous_subject"),("Firma: Gewinnwarnung","no_explicit_relationship")]:
            with self.subTest(title=title):
                r=classify(title)
                self.assertEqual(r["relationship"],"unclear")
                self.assertEqual(r["reason"],reason)
    def test_reporting_direct(self):
        for title in ['Acme delays 10-Q report','Acme verschiebt Quartalsbericht: Aktie fällt','Acme acknowledges "material weaknesses in its internal control over financial reporting"','Acme meldet Schwächen in den Finanzkontrollen']:
            with self.subTest(title=title):
                r=classify(title)
                self.assertEqual((r["relationship"],r["subject"]),("direct","Acme"))
    def test_separate_question(self):
        self.assertEqual(classify("Acme delays 10-Q report. What else don't investors know? - Example")["relationship"],"direct")
    def test_reporting_uncertain(self):
        for title in ["Acme delays 10-Q report?","Acme could delay 10-Q report","Acme delays 10-Q report if needed","Acme shares fall as analysts report expected filing delay","Acme delays 10-Q report, reportedly"]:
            with self.subTest(title=title): self.assertEqual(classify(title)["relationship"],"unclear")
    def test_third_party_not_direct(self):
        self.assertEqual(classify("Major Tech Stocks Tumble Amid Acme Filing Delay")["relationship"],"unclear")
    def test_identity_exact(self):
        from risk_relationship import identity_index, verify_relationship
        index=identity_index([{"title":"Acme Inc","ticker":"ACME"}],[],[("Acme","ACME",("acme",))])
        self.assertEqual(verify_relationship(classify("Acme delays 10-Q"),index)["subject_id"],"ACME")
    def test_identity_overcapture(self):
        from risk_relationship import verify_relationship
        row=verify_relationship(classify("Acme shares slide after it delays 10-Q"),{"acme":{"ACME"}})
        self.assertEqual(row["relationship"],"unclear")
        self.assertEqual(row["identity_status"],"unmatched")
    def test_identity_collision(self):
        from risk_relationship import verify_relationship
        self.assertEqual(verify_relationship(classify("Acme delays 10-Q"),{"acme":{"A","B"}})["identity_status"],"ambiguous")
    def test_identity_indirect(self):
        from risk_relationship import verify_relationship
        row=classify("Firma: Insolvenz von Partner belastet die Aktie")
        self.assertEqual(verify_relationship(row,{"firma":{"A"},"partner":{"B"}})["actor_id"],"B")
        self.assertEqual(verify_relationship(row,{"firma":{"A"}})["relationship"],"unclear")
    def test_identity_empty(self):
        from risk_relationship import verify_relationship
        self.assertEqual(verify_relationship(classify("Acme delays 10-Q"),{})["relationship"],"unclear")
    def test_macro_labour(self):
        for title in ["Überraschender Stellenabbau: USA verlieren 6.000 Jobs vor Fed-Entscheidung - aktien.news","US-Arbeitsmarkt schrumpft im November: Unerwarteter Stellenabbau","US payrolls fall in November"]:
            with self.subTest(title=title):
                r=classify(title)
                self.assertEqual((r["relationship"],r["macro_topic"]),("macro","labour_market"))
    def test_macro_other_topics(self):
        for title,topic in [("Inflation in Deutschland steigt","inflation"),("Fed raises interest rates","interest_rates"),("Deutsche Wirtschaft schrumpft","economic_growth")]:
            with self.subTest(title=title): self.assertEqual(classify(title)["macro_topic"],topic)
    def test_macro_not_company(self):
        for title in ["Acme cuts jobs in USA","Acme shares fall after Fed raises interest rates","US-Arbeitsmarkt könnte schrumpfen","US payrolls fall?"]:
            with self.subTest(title=title): self.assertNotEqual(classify(title)["relationship"],"macro")
    def test_macro_identity_and_baseline(self):
        from risk_relationship import verify_relationship
        row=annotate({"items":[{"title":"US-Arbeitsmarkt schrumpft","level":"high"}]})["items"][0]
        r=verify_relationship(row,{})
        self.assertEqual((r["relationship"],r["identity_status"],r["level"]),("macro","not_applicable","high"))
    def test_analyst_actions(self):
        from risk_relationship import analyst_details
        for title,action in [("Acme: Rating Downgrade","downgrade"),("Analyst upgrades Acme","upgrade"),("Analyst senkt Kursziel für Acme","target_down"),("Kursziel steigt auf 50 Euro","target_up"),("Acme: Kaufempfehlung","buy"),("Acme: Hold rating","hold"),("Acme: Verkaufsempfehlung","sell")]:
            with self.subTest(title=title): self.assertIn(action,analyst_details(title)["analyst_actions"])
    def test_analyst_uncertainty(self):
        from risk_relationship import analyst_details
        self.assertEqual(analyst_details("Keine Kaufempfehlung für Acme")["analyst_status"],"uncertain")
        self.assertEqual(analyst_details("Kursziel sinkt?")["analyst_actions"],[])
    def test_analyst_context_only(self):
        from risk_relationship import analyst_details
        self.assertEqual(analyst_details("Acme: Aktienanalyse")["analyst_status"],"context_only")
        self.assertEqual(analyst_details("Acme meldet Gewinnwarnung")["analyst_status"],"none")
    def test_analyst_mixed(self):
        row=annotate({"items":[{"title":"Acme meldet Gewinnwarnung - Kursziel sinkt","level":"high"}]})["items"][0]
        self.assertEqual((row["relationship"],row["analyst_actions"],row["level"]),("direct",["target_down"],"high"))
    def test_analyst_multiple(self):
        from risk_relationship import analyst_details
        self.assertEqual(analyst_details("Kursziel sinkt - Verkaufsempfehlung")["analyst_actions"],["target_down","sell"])
    def test_analyst_german_downgrade(self):
        from risk_relationship import analyst_details
        self.assertEqual(analyst_details("Renk-Aktie stürzt nach Analysten-Downgrade ab – zu Recht? - wallstreetONLINE")["analyst_actions"],["downgrade"])
        self.assertEqual(analyst_details("Kursziel gesenkt: Renk-Aktie gibt nach Analysten-Downgrade deutlich nach - zu Recht? - FinanzNachrichten.de")["analyst_actions"],["downgrade","target_down"])
    def test_analyst_followup_still_uncertain(self):
        from risk_relationship import analyst_details
        for title in ["Analysten-Downgrade?","Kein Analysten-Downgrade – zu Recht?","Analysten-Downgrade erwartet – zu Recht?"]:
            with self.subTest(title=title): self.assertEqual(analyst_details(title)["analyst_status"],"uncertain")
    def test_event_pairs(self):
        from risk_relationship import possible_event_pairs
        rows=annotate({"items":[{"title":title,"url":"https://example.com/"+str(i),"date":"2026-12-07T10:00:00+00:00"} for i,title in enumerate(["Renk-Aktie stürzt nach Analysten-Downgrade ab – zu Recht?","Renk-Aktie gibt nach Analysten-Downgrade deutlich nach – zu Recht?"])]})["items"]
        self.assertEqual(len(possible_event_pairs(rows,{"renk":{"R"}})["pairs"]),1)
        self.assertEqual(len(possible_event_pairs(rows,{"renk":{"R","S"}})["pairs"]),0)
        self.assertEqual(len(possible_event_pairs(rows,{})["pairs"]),0)
        rows[1]["date"]="2026-12-04T10:00:00+00:00"
        self.assertEqual(len(possible_event_pairs(rows,{"renk":{"R"}})["pairs"]),0)
    def test_event_conflicting_numbers(self):
        from risk_relationship import possible_event_pairs
        rows=annotate({"items":[{"title":"Acme: Kursziel gesenkt auf "+str(n)+" Euro","url":"https://example.com/"+str(n),"date":"2026-12-07T10:00:00+00:00"} for n in (50,60)]})["items"]
        result = possible_event_pairs(rows, {"acme": {"A"}})
        self.assertEqual(result["pairs"], [])
        self.assertEqual(result["pair_reasons"], {"conflicting_numbers": 1})
        self.assertEqual(result["pair_review"][0]["price_targets"], [
            {"quantity": "price_target", "currency": "EUR", "value": "50"},
            {"quantity": "price_target", "currency": "EUR", "value": "60"},
        ])

    def compare_number_headlines(self, *titles):
        from risk_relationship import possible_event_pairs, verify_relationship
        index = {"nvidia": {"NVDA"}, "acme": {"A"}}
        rows = annotate({"items": [
            {"title": title, "url": f"https://example.com/{i}",
             "date": "2026-12-07T10:00:00+00:00", "categories": ["reporting"]}
            for i, title in enumerate(titles)
        ]})["items"]
        return possible_event_pairs([verify_relationship(row, index) for row in rows], index)

    def test_event_filing_and_stock_performance(self):
        result = self.compare_number_headlines(
            "Nvidia meldet Schwächen in den Finanzkontrollen: 10-Q im Fokus",
            "Nvidia meldet Schwächen in den Finanzkontrollen: Aktie fällt 40 %",
        )
        self.assertEqual(len(result["pairs"]), 1)
        self.assertEqual(result["pairs"][0]["number_comparison"], "missing_explicit_target")

    def test_event_matching_targets_with_other_numbers(self):
        result = self.compare_number_headlines(
            "Acme: Kursziel gesenkt auf 50,00 Euro, Aktie fällt 4 %",
            "Acme: Kursziel gesenkt auf 50 EUR, Aktie fällt 6 %",
        )
        self.assertEqual(len(result["pairs"]), 1)
        self.assertEqual(result["pairs"][0]["number_comparison"], "matching_targets")

    def test_event_targets_in_different_currencies(self):
        result = self.compare_number_headlines(
            "Acme: Price target lowered to USD 50 after rating downgrade",
            "Acme: Price target lowered to EUR 60 after rating downgrade",
        )
        self.assertEqual(len(result["pairs"]), 1)
        self.assertEqual(result["pairs"][0]["number_comparison"], "different_currencies")

    def test_ambiguous_prices_are_skipped(self):
        from risk_relationship import explicit_price_target
        for title in (
            "Acme: Kursziel gesenkt auf 50",
            "Acme: Analystenabstufung, Aktie bei 60 Euro",
            "Acme: Price target lowered from $80 to $60",
            "Acme: Price target lowered to $50–60",
            "Acme: Price target lowered to $50 CAD",
            "Acme: Price target lowered to USD 50 to USD 60",
            "Acme: Price target lowered to $1,200",
            "Acme: Price target $50, second price target $60",
        ):
            with self.subTest(title=title):
                self.assertIsNone(explicit_price_target(title))

    def test_noncomparable_numbers_still_require_text_similarity(self):
        result = self.compare_number_headlines(
            "Acme: Rating downgrade after the 2026 conference",
            "Acme: Rating downgrade - unexpected restructuring of worldwide subsidiaries affects 441 jobs",
        )
        self.assertEqual(result["pairs"], [])
        self.assertEqual(result["pair_reasons"], {"low_similarity": 1})
        self.assertEqual(result["pair_review"][0]["number_comparison"], "missing_explicit_target")
    def test_event_diagnostic_identity(self):
        from risk_relationship import possible_event_pairs
        rows=annotate({"items":[{"title":"Renk-Aktie nach Analysten-Downgrade","url":"https://example.com/a","date":"2026-12-07T10:00:00+00:00"}]})["items"]
        for index,reason in [({},"identity_missing"),({"renk":{"A","B"}},"identity_ambiguous")]:
            result=possible_event_pairs(rows,index)
            self.assertEqual(result["article_reasons"],{reason:1})
            self.assertEqual(result["pairs"],[])
    def test_event_diagnostic_gap(self):
        from risk_relationship import possible_event_pairs
        rows=annotate({"items":[{"title":"Renk-Aktie nach Analysten-Downgrade","url":"https://example.com/"+str(i),"date":date} for i,date in enumerate(["2026-12-07T10:00:00+00:00","2026-12-04T10:00:00+00:00"])]})["items"]
        result=possible_event_pairs(rows,{"renk":{"R"}})
        self.assertEqual(result["article_reasons"],{"eligible":2})
        self.assertEqual(result["pair_reasons"],{"date_gap":1})
        self.assertEqual(result["pair_review"][0]["hours"],72)
        self.assertEqual(result["pairs"],[])
    def test_renk_reviewed_aliases(self):
        from risk_relationship import identity_index
        index=identity_index([], [{"name":"RENK Group AG","isin":"DE000RENK730"}], [])
        for name in ("renk","renk group","renk group ag"):
            self.assertEqual(index[name],{"ISIN:DE000RENK730"})
    def test_renk_alias_collision_preserved(self):
        from risk_relationship import identity_index
        index=identity_index([{"title":"RENK","ticker":"OTHER"}], [], [])
        self.assertEqual(index["renk"],{"OTHER","ISIN:DE000RENK730"})
    def test_renk_event_with_reviewed_alias(self):
        from risk_relationship import identity_index, possible_event_pairs
        rows=annotate({"items":[{"title":title,"url":"https://example.com/"+str(i),"date":"2026-12-07T10:00:00+00:00"} for i,title in enumerate(["Renk-Aktie stürzt nach Analysten-Downgrade ab – zu Recht?","Renk-Aktie gibt nach Analysten-Downgrade deutlich nach – zu Recht?"])]})["items"]
        result=possible_event_pairs(rows,identity_index([],[],[]))
        self.assertEqual(result["eligible_articles"],2)
        self.assertEqual(len(result["pairs"]),1)

    def nvidia_reporting_rows(self):
        from risk_relationship import verify_relationship

        german = ("Nvidia verschiebt Quartalsbericht: 40 Prozent unter dem Rekordhoch - aktien.news",
                  "aktien.news", "2026-12-05T09:12:14+00:00")
        english = [
            ("Nvidia delays 10-Q report after revealing a breakdown in internal safeguards. "
             "What else don't investors know? - Yahoo Finance",
             "Yahoo Finance", "2026-12-04T23:29:19+00:00"),
            ("Nvidia delays 10-Q report, investigates ex-sales chief for relationship with customer - CNBC",
             "CNBC", "2026-12-04T21:50:39+00:00"),
            ("Nvidia delays 10-Q, admits management failings as scrutiny over Huang mounts - Reuters",
             "Reuters", "2026-12-04T14:19:00+00:00"),
        ]
        index = {"nvidia": {"NVDA"}}
        rows = annotate({"items": [
            {"title": title, "source": source, "date": date, "level": "high",
             "url": f"https://example.com/{i}", "categories": ["Berichtsverzögerung"]}
            for i, (title, source, date) in enumerate((german, *english))
        ]})["items"]
        return [verify_relationship(row, index) for row in rows], index

    def test_nvidia_quarterly_reporting_delay_across_languages(self):
        from risk_relationship import possible_event_pairs

        rows, index = self.nvidia_reporting_rows()
        for other in rows[1:]:
            with self.subTest(source=other["source"]):
                result = possible_event_pairs([rows[0], other], index)
                self.assertEqual(len(result["pairs"]), 1)
                pair = result["pairs"][0]
                self.assertEqual(pair["headline_event"], "quarterly_report_delay")
                self.assertEqual(pair["similarity_method"], "explicit_event")
                self.assertLess(pair["headline_similarity"], 0.65)

    def test_confirmed_nvidia_pairs_make_one_event_with_four_sources(self):
        from risk_relationship import possible_event_pairs

        rows, index = self.nvidia_reporting_rows()
        snapshot = [dict(row) for row in rows]
        result = possible_event_pairs(rows, index)
        self.assertEqual(len(result["pairs"]), 6)
        self.assertEqual(len(result["confirmed_events"]), 1)
        event = result["confirmed_events"][0]
        self.assertEqual((event["report_period_end"], event["status"]),
                         ("2026-10-25", "manually_confirmed"))
        self.assertEqual((event["source_count"], event["pair_count"]), (4, 6))
        self.assertEqual({source["publisher"] for source in event["sources"]},
                         {"aktien.news", "Yahoo Finance", "CNBC", "Reuters"})
        self.assertEqual(rows, snapshot)

    def test_incomplete_or_unreviewed_nvidia_groups_stay_unconfirmed(self):
        from risk_relationship import possible_event_pairs

        rows, index = self.nvidia_reporting_rows()
        changed_title = dict(rows[0], title=rows[0]["title"].replace("40 Prozent", "41 Prozent"))
        cases = ((rows[:-1], 3), ([changed_title, *rows[1:]], 6),
                 ([dict(rows[0], categories=["Finanzkontrollen"]), *rows[1:]], 3))
        for articles, pair_count in cases:
            with self.subTest(pair_count=pair_count):
                result = possible_event_pairs(articles, index)
                self.assertEqual(len(result["pairs"]), pair_count)
                self.assertEqual(result["confirmed_events"], [])

    def test_event_similarity_requires_the_same_explicit_action(self):
        result = self.compare_number_headlines(
            "Nvidia verschiebt Quartalsbericht: 40 Prozent unter dem Rekordhoch",
            "Nvidia meldet Schwächen in den Finanzkontrollen",
        )
        self.assertEqual(result["pairs"], [])
        self.assertEqual(result["pair_review"][0]["similarity_method"], "headline_text")

    def test_event_similarity_falls_back_for_specified_filings(self):
        generic_german = "Nvidia verschiebt Quartalsbericht: 40 Prozent unter dem Rekordhoch"
        for german, english in (
            (generic_german, "Nvidia delays 10-Q filing for Q3"),
            (generic_german, "Nvidia delays 10-Q filing for the third quarter"),
            (generic_german, "Nvidia delays 10-Q/A"),
            ("Nvidia verschiebt Quartalsbericht zum zweiten Quartal", "Nvidia delays 10-Q"),
        ):
            with self.subTest(german=german, english=english):
                result = self.compare_number_headlines(german, english)
                self.assertEqual(result["pairs"], [])
                self.assertEqual(result["pair_review"][0]["similarity_method"], "headline_text")

if __name__=="__main__": unittest.main(verbosity=2)
