"""Normalize filing metadata without interpreting transaction or market impact."""
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import quote

def category(form):
    base=form.removesuffix("/A")
    if base in {"3","4","5"}: return "insider_disclosure"
    if base in {"10-K","20-F","40-F"}: return "annual_report"
    if base=="10-Q": return "quarterly_report"
    if base in {"8-K","6-K"}: return "company_disclosure"
    if base in {"SC 13D","SC 13G","SCHEDULE 13D","SCHEDULE 13G"}: return "ownership_disclosure"
    return "other"

def normalize(profiles):
    events={}
    rejected=0
    for p in profiles:
        cik=p["cik"]
        for f in p["recent_filings"]:
            accession=f["accessionNumber"]
            doc=f["primaryDocument"]
            try:
                if not re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}",accession) or not re.fullmatch(r"[0-9]{10}",cik):
                    raise ValueError("Invalid identifier")
                day=date.fromisoformat(f["filingDate"]).isoformat()
                form=f["form"].strip().upper()
                if not form: raise ValueError("Missing form")
            except (ValueError,TypeError):
                rejected+=1
                continue
            key=f"SEC:{cik}:{accession}"
            event={"event_id":key,"source":"SEC","issuer_id_type":"CIK","issuer_id":cik,
                   "issuer_name":p["name"],"published_date":day,"source_form":form,
                   "category":category(form),"amendment":form.endswith("/A"),
                   "identity_verified":False,"source_url":f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-','')}/{accession}-index.htm",
                   "primary_document":doc}
            if key in events and events[key]!=event:
                raise ValueError("Conflicting duplicate filing")
            events[key]=event
    return sorted(events.values(),key=lambda e:(e["published_date"],e["event_id"]),reverse=True),rejected

def main():
    path=Path("sec_profiles_pilot.json")
    if not path.exists():
        print("Filing events: skipped; profiles unavailable")
        return
    profiles=json.loads(path.read_text())
    events,rejected=normalize(profiles)
    Path("filing_events_pilot.json").write_text(json.dumps(events),encoding="utf-8")
    print("Filing events: "+json.dumps({"profiles":len(profiles),"input":sum(len(p["recent_filings"]) for p in profiles),"events":len(events),"rejected":rejected,"categories":dict(Counter(e["category"] for e in events)),"examples":events[:3]}))

if __name__=="__main__":
    main()
