"""Read-only holdings estimates for single-owner direct common stock trades."""
import json
import sqlite3
from decimal import Decimal
from collections import Counter
from insider_parser import number

def analyze(doc,row):
    if doc["form"]!="4":
        return {"status":"amendment_unresolved"}
    if len(doc["owners"])!=1:
        return {"status":"owner_ambiguous"}
    if row["table"]!="nonDerivativeTable" or row["ownership"]!="D" or (row.get("security") or "").strip().lower()!="common stock":
        return {"status":"unsupported_security_or_ownership"}
    code=row["code"]
    if (code,row["direction"]) not in {("P","A"),("S","D")}:
        return {"status":"unsupported_transaction"}
    shares=number(row.get("shares"))
    after=number(row.get("shares_after"))
    if shares is None or after is None or shares==0:
        return {"status":"missing_or_invalid_amount"}
    before=after+shares if code=="S" else after-shares
    if before<0:
        return {"status":"inconsistent_balance"}
    pct=None if before==0 else str(((shares if code=="P" else -shares)*100/before).quantize(Decimal("0.01")))
    return {"status":"estimated","shares_before":str(before),"shares_after":str(after),"change_pct":pct,"zero_start":before==0,"footnotes_pending":bool(row.get("footnote_ids")),"rule_10b5_1":doc.get("rule_10b5_1")}

def main():
    with sqlite3.connect("file:filing-data-checkout/public-filings/events.sqlite?mode=ro",uri=True) as db:
        records=db.execute("SELECT d.payload,t.ordinal,t.payload FROM insider_documents d JOIN insider_transactions t ON d.event_id=t.event_id ORDER BY d.event_id,t.ordinal").fetchall()
    results=[]
    for d,i,t in records:
        doc,row=json.loads(d),json.loads(t)
        result=analyze(doc,row)
        results.append(result)
        print("Insider holdings: "+json.dumps({"event_id":doc["event_id"],"ordinal":i,"date":row["date"],"owners":[o["name"] for o in doc["owners"]],**result}))
    print("Insider holdings summary: "+json.dumps(dict(Counter(r["status"] for r in results))))

if __name__=="__main__":
    main()
