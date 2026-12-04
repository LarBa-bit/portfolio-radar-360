"""Headline-based risk research hints; no verified risk assessment."""
import json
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
    ("low", "Analystenabstufung", r"\b(?:herabstufung|abgestuft|downgrade)\b"),
    ("low", "Stellenabbau", r"\b(?:stellenabbau|jobabbau|entlassungswelle|layoffs)\b"),
    ("low", "Managementwechsel", r"\b(?:managementwechsel|chefwechsel|ceo tritt zurück|ceo resigns)\b"),
]
NEGATION = re.compile(r"\b(?:keine? (?:insolvenz|gewinnwarnung)|insolvenz abgewendet|gewinnwarnung dementiert)\b", re.I)

def classify(title):
    if NEGATION.search(title):
        return []
    return [{"level": level, "category": category}
            for level, category, pattern in RULES
            if re.search(pattern, title, re.I)]

def build(data):
    results = []
    seen = set()
    for item in data["items"]:
        title = item.get("title", "")
        url = item.get("url", "")
        if not isinstance(title, str) or not isinstance(url, str) or not url.startswith("https://"):
            continue
        hits = classify(title)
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
    print("Risk self-test: 6 checks passed")

if __name__ == "__main__":
    import sys
    if "--self-test" in sys.argv:
        self_test()
    else:
        data = json.loads(Path("news.json").read_text(encoding="utf-8"))
        result = build(data)
        Path("risk.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        print(f"Risk research hints: {len(result['items'])}")
