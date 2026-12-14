"""Descriptive rolling windows over incomplete public pilot coverage."""
import json
import sqlite3
from datetime import date, datetime, timezone, timedelta
from decimal import Decimal
from insider_holdings import analyze
from insider_parser import number

def summarize(records, as_of):
    issuers=sorted({d["issuer_cik"] for d,r in records})
    eligible=[]
    for d,r in records:
        if analyze(d,r)["status"]!="estimated" or not d["owners"][0].get("cik"):
            continue
        try:
            day=date.fromisoformat(r["date"])
        except (ValueError,TypeError):
            continue
        eligible.append((d,r,day))
    out=[]
    for issuer in issuers:
        for days in (7,30,90):
            start=as_of-timedelta(days=days-1)
            for code in ("P","S"):
                selected=[(d,r) for d,r,day in eligible if d["issuer_cik"]==issuer and r["code"]==code and start<=day<=as_of]
                owners={}
                plans={k:{"rows":0,"shares":Decimal(0),"value_estimate":Decimal(0),"priced_rows":0} for k in ("reported","not_reported","unknown")}
                for d,r in selected:
                    o=d["owners"][0]
                    owners[o["cik"]]={"cik":o["cik"],"name":o.get("name"),"title":o.get("title")}
                    flag=d.get("rule_10b5_1")
                    p=plans["reported" if flag in {"true","1"} else "not_reported" if flag in {"false","0"} else "unknown"]
                    p["rows"]+=1
                    p["shares"]+=Decimal(r["shares"])
                    value=number(r.get("reported_value_estimate"))
                    if value is not None:
                        p["value_estimate"]+=value
                        p["priced_rows"]+=1
                out.append({"issuer_cik":issuer,"window_days":days,"start":start.isoformat(),"as_of":as_of.isoformat(),"code":code,"rows":len(selected),"distinct_owners":len(owners),"multiple_owners":len(owners)>=2,"owners":list(owners.values()),"shares":str(sum(p["shares"] for p in plans.values())),"value_estimate":str(sum(p["value_estimate"] for p in plans.values())),"priced_rows":sum(p["priced_rows"] for p in plans.values()),"plans":{k:{a:str(b) if isinstance(b,Decimal) else b for a,b in p.items()} for k,p in plans.items()},"coverage":"partial_pilot","assessment":"descriptive_only"})
    return out

def main():
    with sqlite3.connect("file:filing-data-checkout/public-filings/events.sqlite?mode=ro",uri=True) as db:
        records=[(json.loads(d),json.loads(t)) for d,t in db.execute("SELECT d.payload,t.payload FROM insider_documents d JOIN insider_transactions t ON d.event_id=t.event_id ORDER BY d.event_id,t.ordinal")]
    results=summarize(records,datetime.now(timezone.utc).date())
    for r in results:
        print("Insider company: "+json.dumps(r))
    print("Insider company summary: "+json.dumps({"windows":len(results),"multiple_owner_windows":sum(r["multiple_owners"] for r in results)}))

if __name__=="__main__":
    main()
