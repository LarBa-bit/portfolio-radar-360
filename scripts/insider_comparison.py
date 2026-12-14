"""Descriptive comparisons of disjoint 30-day transaction windows."""
import json
import sqlite3
from collections import defaultdict
from datetime import date, datetime, timezone, timedelta
from decimal import Decimal
from insider_holdings import analyze
from insider_parser import number
from insider_patterns import plan_status

def metrics(rows):
    shares=sum((Decimal(r["shares"]) for d,r,day in rows),Decimal(0))
    values=[number(r.get("reported_value_estimate")) for d,r,day in rows]
    priced=[v for v in values if v is not None]
    return {"rows":len(rows),"trade_days":len({day for d,r,day in rows}),"owners":len({d["owners"][0]["cik"] for d,r,day in rows}),"shares":shares,"value":sum(priced,Decimal(0)) if len(priced)==len(rows) else None,"mean_row_shares":shares/len(rows) if rows else None,"priced_rows":len(priced)}

def compare(records,as_of):
    groups=defaultdict(list)
    for d,r in records:
        if analyze(d,r)["status"]!="estimated" or not d["owners"][0].get("cik"):
            continue
        try:
            day=date.fromisoformat(r["date"])
        except (ValueError,TypeError):
            continue
        age=(as_of-day).days
        if not 0<=age<360:
            continue
        for owner in (None,d["owners"][0]["cik"]):
            for plan in ("all",plan_status(d.get("rule_10b5_1"))):
                groups[(d["issuer_cik"],owner,r["code"],plan)].append((d,r,day))
    out=[]
    for (issuer,owner,code,plan),rows in sorted(groups.items(),key=lambda x:tuple(v or "" for v in x[0])):
        windows=[metrics([x for x in rows if (as_of-x[2]).days//30==i]) for i in range(12)]
        current=windows[0]
        baseline={}
        ratios={}
        for k in current:
            vals=[Decimal(w[k]) for w in windows[1:] if w[k] is not None]
            avg=sum(vals)/len(vals) if vals and (len(vals)==11 or k=="mean_row_shares") else None
            baseline[k]=avg
            ratios[k]=Decimal(current[k])/avg if avg is not None and avg>0 and current[k] is not None else None
        out.append({"issuer_cik":issuer,"owner_cik":owner,"code":code,"plan":plan,"as_of":as_of.isoformat(),"current_start":(as_of-timedelta(days=29)).isoformat(),"baseline_start":(as_of-timedelta(days=359)).isoformat(),"baseline_end":(as_of-timedelta(days=30)).isoformat(),"current":current,"baseline_mean":baseline,"ratio":ratios,"active_baseline_windows":sum(w["rows"]>0 for w in windows[1:]),"windows":windows,"coverage":"partial_pilot_transaction_dates","assessment":"descriptive_only"})
    return out

def main():
    with sqlite3.connect("file:filing-data-checkout/public-filings/events.sqlite?mode=ro",uri=True) as db:
        records=[(json.loads(d),json.loads(t)) for d,t in db.execute("SELECT d.payload,t.payload FROM insider_documents d JOIN insider_transactions t ON d.event_id=t.event_id")]
    results=compare(records,datetime.now(timezone.utc).date())
    for r in results:
        print("Insider comparison: "+json.dumps(r,default=str))
    print("Insider comparison summary: "+json.dumps({"groups":len(results)}))

if __name__=="__main__":
    main()
