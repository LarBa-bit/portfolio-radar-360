import json, urllib.request, xml.etree.ElementTree as ET
import time
from urllib.error import HTTPError, URLError
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlencode
queries = ["Börse Unternehmensnachrichten Aktien", "Aktien Halbleiter Industrie Luftfahrt Verteidigung", "Aktien Robotik Energie Cybersicherheit", "ETF Gold Finanzmärkte"]
queries += [f"{sector} Aktien Börse" for sector in ["Rüstung", "Drohnen", "Luftfahrt", "Raumfahrt", "Halbleiter", "Maschinenbau", "Lebensmittel", "Robotik", "Goldpreis", "Schwellenländer", "Europa ETF", "Nasdaq", "Industrieautomation", "Elektronik", "Verteidigung USA", "Australien Aktien"]]
feeds = [(q, "de", "DE") for q in queries]
feeds += [(q, "en", "US") for q in [
    "public company major contract award", "listed company new orders backlog",
    "stocks revenue growth earnings beat", "public company raises guidance",
    "listed company strategic partnership", "public company product launch innovation",
    "semiconductor stocks contracts", "robotics automation stocks",
    "aerospace defense drone stocks", "cybersecurity stocks contracts",
    "energy technology stocks", "critical minerals rare earth stocks"
]]
feeds += [(q, "en", "GB") for q in [
    "UK European listed companies contract awards", "European stocks earnings growth",
    "European aerospace defense technology stocks", "UK listed companies strategic partnerships"
]]
feeds += [(q, "en", "AU") for q in [
    "ASX companies contract awards", "ASX stocks revenue growth",
    "ASX critical minerals technology stocks", "ASX companies strategic partnerships"
]]
# Public research universe, independent of private portfolios and watchlists.
company_feeds = [
    ("Siemens", "de", "DE"), ("SAP", "de", "DE"),
    ("ASML", "en", "GB"), ("ABB", "en", "GB"),
    ("Schneider Electric", "en", "GB"), ("Vestas", "en", "GB"),
    ("NVIDIA", "en", "US"), ("Broadcom", "en", "US"),
    ("Palo Alto Networks", "en", "US"), ("Rocket Lab", "en", "US"),
    ("WiseTech Global", "en", "AU"), ("Lynas Rare Earths", "en", "AU"),
]
targeted = {(f'"{name}" ' + ("Unternehmen Aktien" if lang == "de" else "company stock"), lang, region)
            for name, lang, region in company_feeds}
feeds += sorted(targeted)
target_stats = {"queries": 0, "successful": 0, "failed": 0, "new_items": 0}
items = {}
errors = []
stats = {}
for query, language, region in feeds:
    key = region + ":" + language
    stat = stats.setdefault(key, {"queries": 0, "successful": 0, "failed": 0, "new_items": 0})
    stat["queries"] += 1
    is_targeted = (query, language, region) in targeted
    if is_targeted:
        target_stats["queries"] += 1
    before = len(items)
    try:
        url = "https://news.google.com/rss/search?" + urlencode({"q": query+" when:2d","hl":language,"gl":region,"ceid":key})
        req = urllib.request.Request(url, headers={"User-Agent":"PortfolioRadarRSS/1.0"})
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=25) as response:
                    root = ET.fromstring(response.read(4000000))
                if root.find("./channel") is None:
                    raise ValueError("Missing RSS channel")
                break
            except (HTTPError, URLError, TimeoutError, ET.ParseError, ValueError) as exc:
                if isinstance(exc, HTTPError) and exc.code not in (408, 429, 500, 502, 503, 504):
                    raise
                if attempt == 2:
                    raise
                delay = 2 ** (attempt + 1)
                if isinstance(exc, HTTPError):
                    retry_after = exc.headers.get("Retry-After", "")
                    if retry_after.isdigit():
                        if int(retry_after) > 60:
                            raise
                        delay = max(delay, int(retry_after))
                print(f"RSS retry {attempt+1}/2: {query} ({type(exc).__name__})")
                time.sleep(delay)
        for item in root.findall("./channel/item"):
            title = item.findtext("title","")
            link = item.findtext("link","")
            if not title or not link.startswith("https://"): continue
            try: date = parsedate_to_datetime(item.findtext("pubDate","")).isoformat()
            except Exception: continue
            items.setdefault(link, {"title":title,"url":link,"source":item.findtext("source",""),"date":date,"language":language,"region":region})
        stat["successful"] += 1
        stat["new_items"] += len(items) - before
        if is_targeted:
            target_stats["successful"] += 1
            target_stats["new_items"] += len(items) - before
    except Exception as exc:
        stat["failed"] += 1
        if is_targeted:
            target_stats["failed"] += 1
        errors.append(key + " " + query + ": " + type(exc).__name__ + (f" HTTP {exc.code}" if isinstance(exc, HTTPError) else ""))
        print("RSS failed: " + errors[-1])
print("RSS coverage: " + json.dumps(stats))
print("RSS targeted companies: " + json.dumps(target_stats))
print(f"RSS unique URLs: {len(items)}")
if len(errors)==len(feeds):
    raise SystemExit("All RSS requests failed; retaining previous data")
Path("news.json").write_text(json.dumps({"updated":datetime.now(timezone.utc).isoformat(),"errors":errors,"coverage_stats":stats,"targeted_stats":target_stats,"items":sorted(items.values(),key=lambda x:x["date"],reverse=True)},ensure_ascii=False),encoding="utf-8")
