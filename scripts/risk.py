"""Headline-based risk research hints; no verified risk assessment."""
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

RULES = [
    ("high", "Insolvenz", r"\b(?:insolvenz(?:antrag|verfahren)?|zahlungsunfähig(?:keit)?|bankruptcy)\b"),
    ("high", "Gewinnwarnung", r"\b(?:gewinnwarnung|profit warning|senkt (?:die |seine )?(?:jahres|gewinn)prognose)\b"),
    ("high", "Bilanzprobleme", r"\b(?:bilanzskandal|bilanzbetrug|accounting fraud)\b"),
    ("medium", "Ermittlungen", r"\b(?:ermittlungen gegen|behördliche ermittlungen|kartellverfahren)\b"),
    ("medium", "Auftragsverlust", r"\b(?:auftragsverlust|verliert (?:einen |den )?(?:großauftrag|auftrag)|auftragsstornierung)\b"),
    ("medium", "Produktionsstopp", r"\b(?:produktionsstopp|produktionsstillstand|production halt)\b"),
    ("high", "Finanzkontrollen", r"\b(?:material weaknesses? in (?:its |internal |financial )*(?:controls?|protocols)|internal control failures?|wesentliche mängel (?:bei|in) (?:den |der )?(?:internen )?finanzkontrollen)\b"),
    ("high", "Prognosesenkung", r"\b(?:senkt (?:die |seine )?(?:ergebnis|umsatz)prognose|senkung der ergebnisprognose|cuts? (?:its )?(?:earnings|revenue|profit) (?:forecast|guidance)|lowers? (?:its )?(?:earnings|profit) guidance)\b"),
    ("medium", "Berichtsverzögerung", r"\b(?:verschiebt (?:den |seinen )?(?:quartalsbericht|geschäftsbericht)|delays? (?:its |the )?(?:10-q|10-k|quarterly report|annual report|sec filing)|(?:10-q|10-k|sec filing|quarterly report) (?:is )?delayed|filing delay)\b"),
    ("medium", "Behördenverfahren", r"\b(?:regulatory investigation|sec investigation|antitrust investigation|regulator opens (?:an )?investigation|behörde leitet (?:ein )?verfahren ein)\b"),
    ("medium", "Lieferprobleme", r"\b(?:lieferengpässe|lieferverzögerungen|produktionsprobleme|production delays?|supply disruptions?|shipment delays?)\b"),
    ("medium", "Entwicklungsrückschlag", r"\b(?:produktentwicklung gescheitert|failed clinical trial|clinical trial fails|failed product launch|scheitert in (?:der )?klinischen studie)\b"),
    ("medium", "Finanzierungsschwierigkeiten", r"\b(?:finanzierungsschwierigkeiten|finanzierung gescheitert|fails to secure financing|financing difficulties|liquidity shortfall|liquiditätsengpass)\b"),
    ("medium", "Kundenverlust", r"\b(?:verliert (?:einen |den )?(?:wichtigen kunden|großkunden)|verlust (?:eines |des )?großkunden|loses (?:a |its )?(?:major|key) customer|loss of (?:a |its )?major customer)\b"),
    ("low", "Analystenabstufung", r"\b(?:herabstufung|abgestuft|downgrade)\b"),
    ("low", "Stellenabbau", r"\b(?:stellenabbau|jobabbau|entlassungswelle|layoffs)\b"),
    ("low", "Managementwechsel", r"\b(?:managementwechsel|chefwechsel|ceo tritt zurück|ceo resigns)\b"),
]
NEGATION = re.compile(r"\b(?:keine? (?:insolvenz|gewinnwarnung)|insolvenz abgewendet|gewinnwarnung dementiert)\b", re.I)

SPECULATIVE = re.compile(r"\b(?:could|might|may|reportedly|rumou?rs?|könnte|möglicherweise|gerüchte|angeblich)\b", re.I)
LOCAL_NEGATION = re.compile(r"\b(?:no|not|without|kein(?:e|en|er)?|ohne)\s+(?:[\w-]+\s+){0,2}$", re.I)
RESOLVED = re.compile(r"^\s+(?:resolved|averted|denied|dementiert|behoben|abgewendet)\b", re.I)
RANK = {"high": 3, "medium": 2, "low": 1}

def classify(title):
    if SPECULATIVE.search(title):
        return []
    hits = []
    for level, category, pattern in RULES:
        for match in re.finditer(pattern, title, re.I):
            if NEGATION.search(match.group()) or LOCAL_NEGATION.search(title[:match.start()]) or RESOLVED.search(title[match.end():]):
                continue
            hits.append({"level": level, "category": category})
            break
    return sorted(hits, key=lambda hit: RANK[hit["level"]], reverse=True)

def build(data, event_mode="legacy"):
    if event_mode not in ("legacy", "expanded"):
        raise ValueError("Invalid risk event mode")
    if event_mode == "expanded":
        from risk_event_shadow import classify_shadow
    results = []
    seen = set()
    for item in data["items"]:
        title = item.get("title", "")
        url = item.get("url", "")
        if not isinstance(title, str) or not isinstance(url, str) or not url.startswith("https://"):
            continue
        hits = classify_shadow(title, item.get("source"))[0] if event_mode == "expanded" else classify(title)
        if not hits or url in seen:
            continue
        seen.add(url)
        results.append({"title": title, "url": url, "source": item.get("source", ""),
                        "date": item.get("date", ""), "level": hits[0]["level"],
                        "categories": [hit["category"] for hit in hits],
                        "status": "unverified_headline"})
    rank = {"high": 3, "medium": 2, "low": 1}
    results.sort(key=lambda x: (rank[x["level"]], x["date"]), reverse=True)
    return {"updated": datetime.now(timezone.utc).isoformat(),
            "event_mode": event_mode,
            "news_updated": data.get("updated"), "errors": data.get("errors", []),
            "coverage": "Headline keyword research hints only; not exhaustive or verified",
            "items": results}

def self_test():
    assert classify("Firma meldet Gewinnwarnung")[0]["level"] == "high"
    assert classify("Firma kündigt Stellenabbau an")[0]["level"] == "low"
    assert classify("Firma meldet keine Gewinnwarnung") == []
    assert classify("Firma eröffnet neues Werk") == []
    assert classify("Ermittlungen gegen Firma")[0]["level"] == "medium"
    item = {"title": "Firma meldet Gewinnwarnung", "url": "https://example.com/news"}
    assert len(build({"items": [item, item]})["items"]) == 1
    cases = [
        ("Firma meldet material weaknesses in internal controls", "high"),
        ("Firma senkt die Ergebnisprognose", "high"),
        ("Firma verschiebt den Quartalsbericht", "medium"),
        ("Firma delays its 10-Q", "medium"),
        ("Firma faces regulatory investigation", "medium"),
        ("Firma meldet Lieferengpässe", "medium"),
        ("Firma reports failed clinical trial", "medium"),
        ("Firma fails to secure financing", "medium"),
        ("Firma loses a major customer", "medium"),
        ("Firma meldet keine Lieferengpässe", None),
        ("Firma reports no material weaknesses in internal controls", None),
        ("Firma could delay its 10-Q", None),
        ("Firma Aktie fällt um 8 Prozent", None),
        ("Firma meldet Stellenabbau und material weaknesses in internal controls", "high"),
        ("Firma meldet keine Gewinnwarnung, aber Produktionsstopp", "medium"),
        ("Firma meldet Lieferengpässe behoben", None),
    ]
    for title, expected in cases:
        hits = classify(title)
        assert (hits[0]["level"] if hits else None) == expected, (title, hits)
    extra = {"items": [{"title": "Firma meldet Dividendenkürzung", "url": "https://example.com/cut"},
                        {"title": "Firma könnte Dividendenkürzung melden", "url": "https://example.com/speculative"}]}
    assert build(extra)["items"] == []
    expanded = build(extra, "expanded")
    assert expanded["event_mode"] == "expanded"
    assert len(expanded["items"]) == 1 and expanded["items"][0]["categories"] == ["Dividendenkürzung"]
    print("Risk self-test: legacy and expanded checks passed")

if __name__ == "__main__":
    import sys
    if "--self-test" in sys.argv:
        self_test()
    else:
        data = json.loads(Path("history/news.json" if Path("history/news.json").exists() else "news.json").read_text(encoding="utf-8"))
        result = build(data, os.environ.get("RADAR_EVENT_MODE", "legacy"))
        print(f"Risk event mode: {result['event_mode']}")
        Path("risk.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        print(f"Risk research hints: {len(result['items'])}")
