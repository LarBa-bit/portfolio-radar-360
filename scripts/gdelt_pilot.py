"""One bounded internal GDELT DOC API pilot; no publisher page requests."""
import json
from datetime import datetime, timezone
from urllib.parse import urlencode,urlsplit
from urllib.request import Request,urlopen
from pathlib import Path
import signal

BASE="https://api.gdeltproject.org/api/v2/doc/doc"
QUERY='("major contract" OR "earnings growth" OR "profit warning")'
LIMIT=50
def normalize(payload,now):
    if not isinstance(payload,dict) or not isinstance(payload.get("articles"),list):
        raise ValueError("Invalid GDELT article list")
    rows={}
    for a in payload["articles"][:LIMIT]:
        if not isinstance(a,dict): continue
        url=a.get("url")
        try:
            u=urlsplit(url)
            if u.scheme!="https" or not u.hostname or u.username or u.password: continue
            seen=datetime.strptime(a["seendate"],"%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
            if seen>now: continue
        except (ValueError,TypeError,KeyError): continue
        rows.setdefault(url,{"url":url,"gdelt_seen_at":seen.isoformat(),"original_published_at":None,
            "domain":u.hostname,"language":str(a.get("language",""))[:80],"source_country":str(a.get("sourcecountry",""))[:80]})
    return list(rows.values())
def main():
    result={"schema_version":1,"attribution":"The GDELT Project","attribution_url":"https://www.gdeltproject.org/","status":"unavailable","items":[]}
    def expired(*args): raise TimeoutError("Pilot time budget")
    signal.signal(signal.SIGALRM,expired)
    signal.alarm(40)
    try:
        url=BASE+"?"+urlencode({"query":QUERY,"mode":"ArtList","format":"json","maxrecords":LIMIT,"timespan":"24h","sort":"DateDesc"})
        with urlopen(Request(url,headers={"User-Agent":"PortfolioRadar360 research pilot"}),timeout=25) as response:
            if urlsplit(response.geturl()).hostname!="api.gdeltproject.org": raise ValueError("Unexpected response host")
            raw=response.read(2000001)
            if len(raw)>2000000: raise ValueError("Response too large")
        result["items"]=normalize(json.loads(raw),datetime.now(timezone.utc))
        result["status"]="ok"
    except Exception as exc:
        result["error"]=type(exc).__name__
        if hasattr(exc,"code"): result["http_status"]=exc.code
    finally: signal.alarm(0)
    Path("gdelt_pilot.json").write_text(json.dumps(result,ensure_ascii=False),encoding="utf-8")
    print("GDELT pilot: "+json.dumps({k:v for k,v in result.items() if k!="items"}|{"accepted":len(result["items"])}))
if __name__=="__main__": main()
