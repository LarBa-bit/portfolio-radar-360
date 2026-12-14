"""Identify topics in linked footnotes, not motives or verified conclusions."""
import json
import re
import sqlite3
from collections import Counter

RULES={
    "trading_plan":r"\b10b5[\s-]*1\b",
    "tax":r"\b(?:tax(?:es|ation)?|withholding)\b",
    "equity_compensation":r"\b(?:restricted stock units?|rsus?|equity awards?|vesting|vested)\b",
    "option_exercise":r"\b(?:stock options?|option exercise|exercise of (?:an? |the )?options?)\b",
    "weighted_average_price":r"\bweighted[\s-]+average(?:[\s-]+(?:sale|purchase))?[\s-]+price\b",
    "gift_or_transfer":r"\b(?:gifts?|gifted|transfers?|transferred|donations?)\b",
}

def analyze(doc,row):
    notes=doc.get("footnotes",{})
    ids=sorted(set(row.get("footnote_ids") or []))
    evidence=[]
    missing=[]
    for fid in ids:
        original=notes.get(fid)
        if not isinstance(original,str) or not original.strip():
            missing.append(fid)
            continue
        normalized=" ".join(original.split())
        topics=sorted(k for k,p in RULES.items() if re.search(p,normalized,re.I))
        evidence.append({"id":fid,"text":original,"topics":topics})
    return {"status":"missing_reference" if missing else "linked_notes" if ids else "no_linked_notes","missing_ids":missing,"evidence":evidence,"topics":sorted({t for e in evidence for t in e["topics"]}),"interpretation":"mentions_only","rule_10b5_1":doc.get("rule_10b5_1")}

def main():
    with sqlite3.connect("file:filing-data-checkout/public-filings/events.sqlite?mode=ro",uri=True) as db:
        records=db.execute("SELECT d.payload,t.ordinal,t.payload FROM insider_documents d JOIN insider_transactions t ON d.event_id=t.event_id ORDER BY d.event_id,t.ordinal").fetchall()
    results=[]
    for d,i,t in records:
        doc,row=json.loads(d),json.loads(t)
        result=analyze(doc,row)
        results.append(result)
        print("Insider footnote: "+json.dumps({"event_id":doc["event_id"],"ordinal":i,"source_url":doc.get("verified_document_url"),**result}))
    print("Insider footnotes summary: "+json.dumps({"rows":len(results),"statuses":dict(Counter(r["status"] for r in results)),"topic_rows":dict(Counter(t for r in results for t in r["topics"]))}))

if __name__=="__main__":
    main()
