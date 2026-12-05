import json, urllib.request, xml.etree.ElementTree as ET
import time
from urllib.error import HTTPError, URLError
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlencode
queries = ["Börse Unternehmensnachrichten Aktien", "Aktien Halbleiter Industrie Luftfahrt Verteidigung", "Aktien Robotik Energie Cybersicherheit", "ETF Gold Finanzmärkte"]
queries += [f"{sector} Aktien Börse" for sector in ["Rüstung", "Drohnen", "Luftfahrt", "Raumfahrt", "Halbleiter", "Maschinenbau", "Lebensmittel", "Robotik", "Goldpreis", "Schwellenländer", "Europa ETF", "Nasdaq", "Industrieautomation", "Elektronik", "Verteidigung USA", "Australien Aktien"]]
items = {}
errors = []
for query in queries:
    try:
        url = "https://news.google.com/rss/search?" + urlencode({"q": query+" when:2d","hl":"de","gl":"DE","ceid":"DE:de"})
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
            items[link] = {"title":title,"url":link,"source":item.findtext("source",""),"date":date}
    except Exception as exc:
        errors.append(query + ": " + type(exc).__name__ + (f" HTTP {exc.code}" if isinstance(exc, HTTPError) else ""))
        print("RSS failed: " + errors[-1])
if len(errors)==len(queries):
    raise SystemExit("All RSS requests failed; retaining previous data")
Path("news.json").write_text(json.dumps({"updated":datetime.now(timezone.utc).isoformat(),"errors":errors,"items":sorted(items.values(),key=lambda x:x["date"],reverse=True)},ensure_ascii=False),encoding="utf-8")
