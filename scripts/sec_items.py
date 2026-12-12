"""Classify official 8-K item metadata, not report body or investment signals."""
import json, os, re, sys, time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from html.parser import HTMLParser

LABELS = {
 "1.01": ("Wesentlicher Vertrag", "prüfen"),
 "1.02": ("Vertragsbeendigung", "risiko"),
 "1.03": ("Insolvenz oder Zwangsverwaltung", "risiko"),
 "1.05": ("Wesentlicher Cybersicherheitsvorfall", "risiko"),
 "2.01": ("Abgeschlossene Übernahme oder Veräußerung", "prüfen"),
 "2.02": ("Geschäftsergebnisse", "prüfen"),
 "2.03": ("Neue finanzielle Verpflichtung", "prüfen"),
 "2.04": ("Auslösung finanzieller Verpflichtungen", "risiko"),
 "2.05": ("Kosten für Restrukturierung oder Aufgabe", "risiko"),
 "2.06": ("Wesentliche Wertminderung", "risiko"),
 "3.01": ("Börsenzulassung oder Listing-Anforderungen", "prüfen"),
 "3.02": ("Nicht registrierte Wertpapieremission", "prüfen"),
 "4.01": ("Wechsel des Abschlussprüfers", "prüfen"),
 "4.02": ("Frühere Abschlüsse nicht verlässlich", "risiko"),
 "5.01": ("Kontrollwechsel", "prüfen"),
 "5.02": ("Management oder Vergütung", "prüfen"),
 "7.01": ("Regulation-FD-Mitteilung", "prüfen"),
 "8.01": ("Sonstiges Ereignis", "prüfen"),
 "9.01": ("Finanzunterlagen und Anlagen", "neutral"),
}
class Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
    def handle_data(self, data):
        self.parts.append(data)
def classify(html):
    parser = Text()
    parser.feed(html)
    text = " ".join(" ".join(parser.parts).split())
    match = re.search(r"\bItems\s+(.*?)(?:Document Format Files|Data Files|Complete submission text file)", text, re.I)
    if not match:
        raise ValueError("Missing SEC Items section")
    codes = list(dict.fromkeys(re.findall(r"\bItem\s+(\d\.\d{2})\s*:", match.group(1), re.I)))
    if not codes:
        raise ValueError("No item codes")
    return [{"code": c, "label": LABELS.get(c, ("Weitere SEC-Kategorie", "prüfen"))[0],
             "level": LABELS.get(c, ("", "prüfen"))[1]} for c in codes]
def main():
    path = Path("filings.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    cache = Path("history/sec_items.json")
    try:
        previous = json.loads(cache.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        previous = {}
    if not isinstance(previous, dict):
        previous = {}
    targets = [x for x in data["items"] if x["form"] in ("8-K", "8-K/A")]
    agent = os.environ.get("SEC_USER_AGENT", "").strip()
    saved, errors, attempts = {}, [], 0
    for row in targets:
        url = row["url"]
        if url in previous and isinstance(previous[url], list) and previous[url]:
            saved[url] = previous[url]
            row["events"] = saved[url]
    for row in targets:
        url = row["url"]
        if url in saved or not agent or data.get('access_blocked') or row.get('cached_metadata') or attempts >= 60:
            continue
        if not re.fullmatch(r"https://www\.sec\.gov/Archives/edgar/data/\d+/\d{18}/\d{10}-\d{2}-\d{6}-index\.htm", url):
            continue
        attempts += 1
        try:
            with urlopen(Request(url, headers={"User-Agent": agent}), timeout=12) as response:
                payload = response.read(2000001)
            if len(payload) > 2000000:
                raise ValueError("Index too large")
            saved[url] = classify(payload.decode("utf-8", errors="replace"))
            row["events"] = saved[url]
        except HTTPError as exc:
            errors.append(f"{row['cik']}: HTTP {exc.code}")
            if exc.code in (403, 429):
                break
        except Exception as exc:
            errors.append(f"{row['cik']}: {type(exc).__name__}")
        finally:
            time.sleep(0.35)
    data["event_analysis"] = {"eligible": len(targets), "classified": len(saved), "requests": attempts,
        "errors": errors, "method": "SEC item metadata", "limit_per_run": 60}
    cache.parent.mkdir(exist_ok=True)
    cache.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print("SEC item analysis: " + json.dumps(data["event_analysis"]))
def self_test():
    sample = "<div>Items</div><div>Item 1.01: Agreement</div><div>Item 9.01: Exhibits</div><h2>Document Format Files</h2>Item 1.03: unrelated"
    rows = classify(sample)
    assert [r["code"] for r in rows] == ["1.01", "9.01"]
    assert rows[0]["level"] == "prüfen"
    assert rows[1]["level"] == "neutral"
    assert classify("Items Item 4.02: Accounts Document Format Files")[0]["level"] == "risiko"
    assert len(classify("Items Item 2.02: Results Item 2.02: Results Data Files")) == 1
    assert classify("Items Item 6.01: Other Data Files")[0]["level"] == "prüfen"
    try:
        classify("<html>Access denied</html>")
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid page accepted")
    print("SEC item self-test: 7 checks passed")
if __name__ == "__main__":
    self_test() if "--self-test" in sys.argv else main()
