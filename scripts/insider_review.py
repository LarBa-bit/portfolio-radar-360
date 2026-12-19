"""Pilot review status, not an issuer risk rating."""
import json
import sqlite3
from datetime import datetime, timezone
from insider_comparison import compare
from insider_patterns import patterns
from insider_anomalies import observations

def review(comparisons, findings):
    output=[]
    for issuer in sorted({r["issuer_cik"] for r in comparisons}):
        rows=[r for r in comparisons if r["issuer_cik"]==issuer]
        obs=[r for r in findings if r["issuer_cik"]==issuer]
        candidates=[r for r in obs if r["status"]=="review_candidate"]
        limited=[r for r in obs if r["status"]=="limited_baseline"]
        # All observations derive from the same SEC transaction source.
        families=["insider_activity"] if candidates else []
        output.append({"issuer_cik":issuer,"status":"yellow" if families else "gray","independent_evidence_families":families,"review_candidates":len(candidates),"limited_baseline":len(limited),"observations":obs,"as_of":rows[0]["as_of"],"coverage":"partial_pilot_transaction_dates","assessment":"review_only","reason":"observed_activity_requires_context" if families else "insufficient_coverage_for_clearance","risk_rating":None})
    return output

def main():
    with sqlite3.connect("file:filing-data-checkout/public-filings/events.sqlite?mode=ro",uri=True) as db:
        records=[(json.loads(d),json.loads(t)) for d,t in db.execute("SELECT d.payload,t.payload FROM insider_documents d JOIN insider_transactions t ON d.event_id=t.event_id")]
    now=datetime.now(timezone.utc).date()
    comparisons=compare(records,now)
    results=review(comparisons,observations(comparisons,patterns(records),now))
    from insider_panel import panel
    from pathlib import Path
    apple=next((r for r in results if r["issuer_cik"]=="0000320193"),None)
    payload=panel("US0378331005",now.isoformat(),apple)
    Path("insider-panel-sec.json").write_text(json.dumps(payload,indent=2),encoding="utf-8")
    print("Insider panel SEC: "+json.dumps(payload))
    for r in results:
        print("Insider review: "+json.dumps(r))
    print("Insider review summary: "+json.dumps({"issuers":len(results),"yellow":sum(r["status"]=="yellow" for r in results),"gray":sum(r["status"]=="gray" for r in results)}))

if __name__=="__main__":
    main()
