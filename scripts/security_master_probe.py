"""Join five public pilot securities against the local GLEIF mapping."""
import json
import sqlite3
from openfigi_probe import main as fetch_summaries, ISINS
from security_master import join_security

def main():
    summaries = fetch_summaries()
    if [s["isin"] for s in summaries] != ISINS:
        raise ValueError("Unexpected pilot securities")
    with sqlite3.connect("file:gleif_search.sqlite?mode=ro", uri=True) as db:
        records = [join_security(db, summary) for summary in summaries]
    with open("security_master_pilot.json", "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)
    for record in records:
        print("Security master: " + json.dumps({k:v for k,v in record.items() if k != "listings"}))

if __name__ == "__main__":
    main()
