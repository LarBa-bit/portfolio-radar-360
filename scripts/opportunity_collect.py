"""Conservative adapter for research hints, not trading signals."""
import json
import re
from pathlib import Path
from datetime import datetime, timezone
from opportunity import build

RULES = [
    ("major_order", r"\b(?:großauftrag|grossauftrag)\b"),
    ("growth", r"\b(?:umsatzwachstum|gewinnwachstum)\b"),
    ("innovation", r"\b(?:produktneuheit|neues produkt)\b"),
    ("partnership", r"\b(?:strategische partnerschaft|kooperation)\b"),
]
def collect(news, insider, risk):
    signals = []
    names = {}
    for item in insider.get("items", []):
        name = item.get("company", "").strip()
        ticker = item.get("ticker", "").strip().upper()
        if name and ticker:
            names.setdefault(name.casefold(), set()).add(ticker)
        if name and ticker and item.get("kind") == "P":
            signals.append(dict(company_id=ticker, company=name,
                category="insider_buy", event_id=item.get("url"),
                url=item.get("url"), date=item.get("date"), source="SEC Form 4"))
    def identity(title):
        # Only exact issuer names at the beginning of a headline.
        matches = [(name, ids) for name, ids in names.items()
                   if re.match(re.escape(name) + r"\s*:", title.casefold())]
        if len(matches) == 1 and len(matches[0][1]) == 1:
            return matches[0][0], next(iter(matches[0][1]))
        return None
    for data, is_risk in [(news, False), (risk, True)]:
        for item in data.get("items", []):
            title = item.get("title", "")
            match = identity(title)
            if not match:
                continue
            name, ticker = match
            url = item.get("url")
            event = re.sub(r"\W+", " ", title.casefold()).strip()
            base = dict(company_id=ticker, company=name, event_id=event,
                        url=url, title=title, source=item.get("source"),
                        date=item.get("date"))
            if is_risk:
                signals.append(dict(base, category="risk", risk_level=item.get("level")))
            elif not re.search(r"\b(?:kein|keine|verliert|verloren|gerücht|möglich|könnte|storniert)\b", title, re.I):
                for category, pattern in RULES:
                    if re.search(pattern, title, re.I):
                        signals.append(dict(base, category=category))
    return {"updated": datetime.now(timezone.utc).isoformat(),
            "coverage": "Limited SEC sample and exact issuer-prefix headline matches; unverified research hints",
            "errors": {key: data.get("errors", []) for key, data in
                       [("news", news), ("insider", insider), ("risk", risk)]},
            "items": build(signals)}

if __name__ == "__main__":
    data = [json.loads(Path(p).read_text(encoding="utf-8"))
            for p in ("news.json", "insider.json", "risk.json")]
    result = collect(*data)
    Path("opportunity.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    print(f"Opportunity research hints: {len(result['items'])}")
