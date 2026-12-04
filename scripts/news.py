import json, urllib.request, xml.etree.ElementTree as ET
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
        with urllib.request.urlopen(req, timeout=25) as response:
            root = ET.fromstring(response.read(4000000))
        for item in root.findall("./channel/item"):
            title = item.findtext("title","")
            link = item.findtext("link","")
            if not title or not link.startswith("https://"): continue
            try: date = parsedate_to_datetime(item.findtext("pubDate","")).isoformat()
            except Exception: continue
            items[link] = {"title":title,"url":link,"source":item.findtext("source",""),"date":date}
    except Exception as exc:
        errors.append(query + ": " + type(exc).__name__)
if len(errors)==len(queries):
    raise SystemExit("All RSS requests failed; retaining previous data")
Path("news.json").write_text(json.dumps({"updated":datetime.now(timezone.utc).isoformat(),"errors":errors,"items":sorted(items.values(),key=lambda x:x["date"],reverse=True)},ensure_ascii=False),encoding="utf-8")
