"""Descriptive pilot patterns, not anomaly scores or investment signals."""
import json
import sqlite3
from collections import defaultdict, Counter
from datetime import date
from decimal import Decimal
from insider_holdings import analyze

def plan_status(flag):
    return "reported" if flag in {"true","1"} else "not_reported" if flag in {"false","0"} else "unknown"

def regular_series(rows):
    by_plan=defaultdict(lambda: defaultdict(Decimal))
    for day,shares,flag,_ in rows:
        by_plan[plan_status(flag)][day]+=shares
    output=[]
    for plan,daily in sorted(by_plan.items()):
        days=sorted(daily)
        i=0
        while i+2<len(days):
            j=i+1
            while j+1<len(days):
                candidate=days[i:j+2]
                gaps=[(b-a).days for a,b in zip(candidate,candidate[1:])]
                amounts=[daily[d] for d in candidate]
                if max(gaps)-min(gaps)>1 or max(amounts)>min(amounts)*Decimal("1.05"):
                    break
                j+=1
            if j-i>=2:
                selected=days[i:j+1]
                output.append({"plan_status":plan,"dates":[d.isoformat() for d in selected],"daily_shares":[str(daily[d]) for d in selected],"interval_days":[(b-a).days for a,b in zip(selected,selected[1:])],"total_shares":str(sum(daily[d] for d in selected))})
                i=j+1
            else:
                i+=1
    return output

def patterns(records):
    groups=defaultdict(list)
    for doc,row in records:
        if analyze(doc,row)["status"]!="estimated":
            continue
        owner=doc["owners"][0]
        if not owner.get("cik"):
            continue
        try:
            day=date.fromisoformat(row["date"])
        except (ValueError,TypeError):
            continue
        groups[(doc["issuer_cik"],owner["cik"],row["code"])].append((day,Decimal(row["shares"]),doc.get("rule_10b5_1"),owner.get("name")))
    output=[]
    for (issuer,owner,code),rows in sorted(groups.items()):
        rows.sort(key=lambda r:r[0])
        days=sorted({r[0] for r in rows})
        gaps=[(b-a).days for a,b in zip(days,days[1:])]
        daily=defaultdict(Decimal)
        for day,shares,_,_ in rows:
            daily[day]+=shares
        regular=len(days)>=3 and len(set(gaps))==1 and len(set(daily.values()))==1
        clustered=any((b-a).days<=3 for a,b in zip(days,days[1:]))
        plans=Counter("reported" if r[2] in {"true","1"} else "not_reported" if r[2] in {"false","0"} else "unknown" for r in rows)
        output.append({"issuer_cik":issuer,"owner_cik":owner,"owner_name":rows[-1][3],"code":code,"rows":len(rows),"distinct_days":len(days),"first_date":days[0].isoformat(),"last_date":days[-1].isoformat(),"interval_days":gaps,"equal_daily_quantity":len(set(daily.values()))==1 if len(days)>1 else None,"regular_equal_quantity":regular,"cluster_within_3_days":clustered,"total_shares":str(sum(daily.values())),"plan_rows":dict(plans),"regular_series":regular_series(rows),"assessment":"descriptive_only"})
    return output

def main():
    with sqlite3.connect("file:filing-data-checkout/public-filings/events.sqlite?mode=ro",uri=True) as db:
        records=[(json.loads(d),json.loads(t)) for d,t in db.execute("SELECT d.payload,t.payload FROM insider_documents d JOIN insider_transactions t ON d.event_id=t.event_id")]
    results=patterns(records)
    for result in results:
        print("Insider pattern: "+json.dumps(result))
    print("Insider patterns summary: "+json.dumps({"groups":len(results),"regular":sum(r["regular_equal_quantity"] for r in results),"clustered":sum(r["cluster_within_3_days"] for r in results),"series":sum(len(r["regular_series"]) for r in results)}))

if __name__=="__main__":
    main()
