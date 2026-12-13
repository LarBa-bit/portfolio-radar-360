"""Persist only allowlisted public SEC pilot events; no portfolio data."""
import json
import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from event_store import ingest

def main():
    events=json.loads(Path("filing_events_pilot.json").read_text())
    allowed={"0000320193","0001107457"}
    fields={"event_id","source","issuer_id_type","issuer_id","issuer_name","published_date","source_form","category","amendment","identity_verified","source_url","primary_document"}
    if not events or any(e["source"]!="SEC" or e["issuer_id_type"]!="CIK" or e["issuer_id"] not in allowed or set(e)!=fields for e in events):
        raise ValueError("Missing or unexpected public pilot events")
    path=Path("filing-data-checkout/public-filings/events.sqlite")
    path.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(path) as db:
        stats=ingest(db,events,datetime.now(timezone.utc).isoformat())
        total=db.execute("SELECT count(*) FROM events").fetchone()[0]
    print("Persistent event store: "+json.dumps({"stats":stats,"stored":total}))

if __name__=="__main__":
    main()
