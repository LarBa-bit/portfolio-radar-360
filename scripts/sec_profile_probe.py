"""Bounded SEC submissions pilot; profile retrieval does not verify LEI identity."""
import json
import os
import time
from pathlib import Path
from collections import Counter
from datetime import date, datetime, timezone, timedelta
from urllib.request import Request, urlopen

def parse(payload, cik, as_of=None):
    if str(payload["cik"]).zfill(10)!=cik:
        raise ValueError("Unexpected CIK")
    recent=payload["filings"]["recent"]
    fields=("form","filingDate","accessionNumber","primaryDocument")
    if len({len(recent[k]) for k in fields})!=1:
        raise ValueError("Inconsistent filing arrays")
    filings=[dict(zip(fields,values)) for values in zip(*(recent[k] for k in fields))]
    selected=filings[:20]
    if cik=="0000320193":
        as_of=as_of or datetime.now(timezone.utc).date()
        start=as_of-timedelta(days=364)
        selected=list({r["accessionNumber"]:r for r in selected+[
            r for r in filings if r["form"] in {"4","4/A"} and start<=date.fromisoformat(r["filingDate"])<=as_of
        ]}.values())
        print("SEC history metadata: "+json.dumps({"start":start.isoformat(),"as_of":as_of.isoformat(),"recent_oldest":min((r["filingDate"] for r in filings),default=None),"archive_overlap":any(a.get("filingTo","")>=start.isoformat() and a.get("filingFrom","")<=as_of.isoformat() for a in payload["filings"].get("files",[])),"form4_in_window":sum(r["form"] in {"4","4/A"} and start<=date.fromisoformat(r["filingDate"])<=as_of for r in selected)}))
    return {"cik":cik,"name":payload["name"],"tickers":payload.get("tickers",[]),
            "exchanges":payload.get("exchanges",[]),"sic":payload.get("sic"),
            "sic_description":payload.get("sicDescription"),"addresses":payload.get("addresses",{}),
            "former_names":payload.get("formerNames",[]),"lei":payload.get("lei"),
            "recent_form_counts":dict(Counter(r["form"] for r in filings)),
            "recent_filings":selected,"identity_verified":False,"source":"SEC submissions"}

def main():
    agent=os.environ.get("SEC_USER_AGENT","").strip()
    path=Path("sec_identity_pilot.json")
    if not agent or not path.exists():
        print("SEC profiles: skipped; missing configuration or candidates")
        return
    candidates=json.loads(path.read_text())
    ciks=sorted({c for r in candidates if r["status"]=="candidate" for c in r["candidate_ciks"]})[:5]
    results=[]
    for cik in ciks:
        if len(cik)!=10 or not cik.isascii() or not cik.isdigit():
            raise ValueError("Invalid CIK")
        try:
            url=f"https://data.sec.gov/submissions/CIK{cik}.json"
            with urlopen(Request(url,headers={"User-Agent":agent,"Accept":"application/json"}),timeout=30) as response:
                raw=response.read(20000001)
            if len(raw)>20000000:
                raise ValueError("Profile too large")
            profile=parse(json.loads(raw),cik)
            results.append(profile)
            print("SEC profile: "+json.dumps({k:v for k,v in profile.items() if k!="recent_filings"}))
        except Exception as exc:
            print("SEC profile unavailable: "+json.dumps({"cik":cik,"error":str(exc)[:200]}))
        time.sleep(0.25)
    Path("sec_profiles_pilot.json").write_text(json.dumps(results),encoding="utf-8")
    print("SEC profiles: "+json.dumps({"requested":len(ciks),"retrieved":len(results)}))

if __name__=="__main__":
    main()
