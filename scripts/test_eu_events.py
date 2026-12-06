import unittest
from eu_events import classify
from eu_filings import normalize

class EventTests(unittest.TestCase):
    def test_categories(self):
        cases=[
            ("AG erhält neuen Großauftrag","major_order","chance"),
            ("AG hebt Jahresprognose an","guidance_up","chance"),
            ("AG: Umsatz steigt um 20 Prozent","revenue_growth","chance"),
            ("AG steigert Gewinn um 15 Prozent","profit_growth","chance"),
            ("AG vereinbart strategische Partnerschaft","partnership","chance"),
            ("AG veröffentlicht Gewinnwarnung","profit_warning","risk"),
            ("AG senkt Jahresprognose","guidance_down","risk"),
            ("AG storniert Großauftrag","order_cancelled","risk"),
            ("AG stellt Insolvenzantrag","insolvency","risk"),
            ("AG beschließt Kapitalerhöhung","capital_increase","context"),
            ("AG startet Aktienrückkaufprogramm","buyback","context"),
            ("AG meldet Fusion","merger","context"),
            ("AG schließt Finanzierung ab","financing","context"),
        ]
        for title,key,direction in cases:
            with self.subTest(title=title):
                x=classify(title,"ad_hoc")
                self.assertEqual((x["event_category"],x["event_direction"],x["event_status"]),(key,direction,"headline_hint"))
    def test_casefold_variants(self):
        for title in ["AG storniert Großauftrag","AG storniert Grossauftrag","AG storniert GROSSAUFTRAG","Großauftrag wurde storniert"]:
            with self.subTest(title=title):
                self.assertEqual(classify(title,"ad_hoc")["event_category"],"order_cancelled")
        self.assertEqual(classify("AG schließt strategische Partnerschaft","ad_hoc")["event_category"],"partnership")
        self.assertEqual(classify("Großauftrag erhalten","ad_hoc")["event_category"],"major_order")
    def test_uncertain(self):
        for title in ["AG erhält keinen Großauftrag","AG dementiert Gerüchte: AG erhält Großauftrag","AG plant Kapitalerhöhung","AG könnte Großauftrag erhalten","AG meldet keine Gewinnwarnung","AG meldet möglichen Insolvenzantrag"]:
            with self.subTest(title=title):
                self.assertIsNone(classify(title,"ad_hoc")["event_category"])
    def test_prior(self):
        self.assertEqual(classify("Wie bereits gemeldet: AG erhält Großauftrag","ad_hoc")["event_status"],"prior_or_update")
    def test_mixed(self):
        self.assertEqual(classify("AG erhält Großauftrag, senkt aber Jahresprognose","ad_hoc")["event_status"],"ambiguous")
    def test_negative_growth(self):
        self.assertIsNone(classify("Umsatzwachstum verlangsamt sich","ad_hoc")["event_category"])
    def test_other_type(self):
        self.assertEqual(classify("AG erhält Großauftrag","directors_dealings")["event_status"],"unsupported_type")
    def test_no_match(self):
        self.assertEqual(classify("AG veröffentlicht Geschäftsbericht","corporate_news")["event_status"],"no_match")
    def test_integration(self):
        row=normalize({"source":"fixture","company":"Example AG","title":"AG erhält Großauftrag","url":"https://example.invalid/1","published_at":"2026-12-05T12:00:00Z","type":"ad_hoc"})
        self.assertEqual(row["event_category"],"major_order")
        self.assertEqual(row["identity_status"],"unverified")

if __name__=="__main__": unittest.main()
