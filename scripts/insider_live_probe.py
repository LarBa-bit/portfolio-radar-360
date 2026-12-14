"""Bounded public Apple Form 4 probe; no persistence or investment signals."""
import json
import os
import re
import time
import sqlite3
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
from collections import Counter
from urllib.request import Request, urlopen
from insider_parser import parse

def urls(event):
    cik=event["issuer_id"]
    accession=event["event_id"].split(":")[-1]
    doc=event["primary_document"].split("/")[-1]
    if cik!="0000320193" or not re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}",accession) or not re.fullmatch(r"[A-Za-z0-9_.-]+\.xml",doc,re.I):
        raise ValueError("Unexpected pilot filing identifiers")
    return [f"https://www.sec.gov/Archives/edgar/data/{c}/{accession.replace('-','')}/{doc}" for c in dict.fromkeys([int(cik),int(accession[:10])])]

def main():
    agent=os.environ.get("SEC_USER_AGENT","").strip()
    if not agent:
        raise ValueError("SEC_USER_AGENT missing")
    events=json.loads(Path("filing_events_pilot.json").read_text())
    as_of=datetime.now(timezone.utc).date()
    start=as_of-timedelta(days=364)
    candidates=[e for e in events if e["issuer_id"]=="0000320193" and e["source_form"] in {"4","4/A"} and start<=date.fromisoformat(e["published_date"])<=as_of]
    known={}
    path=Path("filing-data-checkout/public-filings/events.sqlite")
    if path.exists():
        with sqlite3.connect(f"file:{path}?mode=ro",uri=True) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='insider_documents'").fetchone():
                known={k:json.loads(v) for k,v in db.execute("SELECT event_id,payload FROM insider_documents")}
    cached=[known[e["event_id"]] for e in candidates if e["event_id"] in known]
    missing=[e for e in candidates if e["event_id"] not in known]
    selected=missing[:40]
    results=list(cached)
    for e in selected:
        errors=[]
        for url in urls(e):
            try:
                time.sleep(0.5)
                with urlopen(Request(url,headers={"User-Agent":agent,"Accept":"application/xml,text/xml"}),timeout=30) as response:
                    raw=response.read(2000001)
                    if response.geturl()!=url:
                        raise ValueError("Unexpected redirect")
                result=parse(raw,e["issuer_id"])
                if result["form"]!=e["source_form"]:
                    raise ValueError("Form mismatch")
                result.update(event_id=e["event_id"],verified_document_url=url)
                results.append(result)
                print("Insider document: "+json.dumps({k:v for k,v in result.items() if k!="footnotes"}))
                break
            except Exception as exc:
                errors.append({"url":url,"error":str(exc)[:200]})
        else:
            print("Insider unavailable: "+json.dumps({"event_id":e["event_id"],"errors":errors}))
    Path("insider_live_pilot.json").write_text(json.dumps(results),encoding="utf-8")
    rows=[t for r in results for t in r["transactions"]]
    print("Insider live: "+json.dumps({"requested":len(selected),"parsed":len(results),"transactions":len(rows),"categories":dict(Counter(t["category"] for t in rows))}))
    print("Insider history coverage: "+json.dumps({"start":start.isoformat(),"as_of":as_of.isoformat(),"discovered":len(candidates),"cached":len(cached),"attempted":len(selected),"downloaded":len(results)-len(cached),"remaining":len(candidates)-len(results),"complete_for_discovered":len(results)==len(candidates)}))
    if not results:
        raise RuntimeError("No live or cached Form 4 documents parsed")

if __name__=="__main__":
    main()
