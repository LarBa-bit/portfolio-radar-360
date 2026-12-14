"""Rule-based observations, never risk scores or notifications."""
import json
import sqlite3
from datetime import datetime, timezone, timedelta, date
from decimal import Decimal
from insider_comparison import compare
from insider_patterns import patterns

def observations(comparisons, pattern_groups, as_of):
    out=[]
    for r in comparisons:
        if not r["current"]["rows"]:
            continue
        weak=r["active_baseline_windows"]<6
        hits=[]
        for key in ("value","shares","trade_days","mean_row_shares","owners"):
            ratio=r["ratio"][key]
            if ratio is not None and ratio>=2 and (key!="owners" or r["current"]["owners"]>=3):
                hits.append({"metric":key,"ratio":str(ratio)})
        if hits or weak:
            out.append({"issuer_cik":r["issuer_cik"],"owner_cik":r["owner_cik"],"code":r["code"],"plan":r["plan"],"kind":"historical_comparison","status":"limited_baseline" if weak else "review_candidate","active_baseline_windows":r["active_baseline_windows"],"hits":hits,"coverage":r["coverage"]})
    start=as_of-timedelta(days=29)
    for p in pattern_groups:
        series=p["regular_series"]
        for a,b in zip(series,series[1:]):
            if a["plan_status"]!=b["plan_status"]:
                continue
            change_day=date.fromisoformat(b["dates"][0])
            if not start<=change_day<=as_of or date.fromisoformat(b["dates"][-1])>as_of:
                continue
            old=Decimal(a["total_shares"])/len(a["dates"])
            new=Decimal(b["total_shares"])/len(b["dates"])
            if old>0 and abs(new/old-1)>=Decimal("0.25"):
                out.append({"issuer_cik":p["issuer_cik"],"owner_cik":p["owner_cik"],"code":p["code"],"plan":b["plan_status"],"kind":"series_quantity_change","status":"review_candidate","change_date":change_day.isoformat(),"ratio":str(new/old),"coverage":"partial_pilot_transaction_dates"})
    return out

def main():
    with sqlite3.connect("file:filing-data-checkout/public-filings/events.sqlite?mode=ro",uri=True) as db:
        records=[(json.loads(d),json.loads(t)) for d,t in db.execute("SELECT d.payload,t.payload FROM insider_documents d JOIN insider_transactions t ON d.event_id=t.event_id")]
    now=datetime.now(timezone.utc).date()
    results=observations(compare(records,now),patterns(records),now)
    for r in results:
        print("Insider observation: "+json.dumps(r))
    print("Insider observations summary: "+json.dumps({"observations":len(results),"review_candidates":sum(r["status"]=="review_candidate" for r in results),"limited_baseline":sum(r["status"]=="limited_baseline" for r in results),"assessment":"descriptive_only"}))

if __name__=="__main__":
    main()
