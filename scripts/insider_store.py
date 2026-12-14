"""Store parsed public filings by accession and row ordinal; amendments remain separate."""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

def ingest(db, documents, now):
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("CREATE TABLE IF NOT EXISTS insider_documents(event_id TEXT PRIMARY KEY REFERENCES events(id), payload TEXT NOT NULL, first_seen TEXT NOT NULL, last_seen TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS insider_transactions(event_id TEXT REFERENCES insider_documents(event_id), ordinal INTEGER, payload TEXT NOT NULL, PRIMARY KEY(event_id,ordinal))")
    stats={"new_documents":0,"known_documents":0,"changed_documents":0,"new_rows":0}
    with db:
        for doc in documents:
            key=doc["event_id"]
            parent=db.execute("SELECT payload FROM events WHERE id=?",(key,)).fetchone()
            if not parent:
                raise ValueError("Missing parent event")
            event=json.loads(parent[0])
            if doc["issuer_cik"]!="0000320193" or event["issuer_id"]!=doc["issuer_cik"] or event["source"]!="SEC" or event["source_form"]!=doc["form"] or doc["form"] not in {"4","4/A"}:
                raise ValueError("Unexpected pilot document")
            payload=json.dumps(doc,sort_keys=True,ensure_ascii=False)
            old=db.execute("SELECT payload FROM insider_documents WHERE event_id=?",(key,)).fetchone()
            if old:
                stats["known_documents"]+=1
                if old[0]!=payload:
                    stats["changed_documents"]+=1
                db.execute("UPDATE insider_documents SET payload=?,last_seen=? WHERE event_id=?",(payload,now,key))
            else:
                stats["new_documents"]+=1
                db.execute("INSERT INTO insider_documents VALUES (?,?,?,?)",(key,payload,now,now))
                stats["new_rows"]+=len(doc["transactions"])
            if not old or old[0]!=payload:
                db.execute("DELETE FROM insider_transactions WHERE event_id=?",(key,))
                db.executemany("INSERT INTO insider_transactions VALUES (?,?,?)",[(key,i,json.dumps(row,sort_keys=True,ensure_ascii=False)) for i,row in enumerate(doc["transactions"])])
    return stats

def main():
    docs=json.loads(Path("insider_live_pilot.json").read_text())
    if not docs:
        raise ValueError("No insider documents")
    with sqlite3.connect("filing-data-checkout/public-filings/events.sqlite") as db:
        first=ingest(db,docs,datetime.now(timezone.utc).isoformat())
        replay=ingest(db,docs,datetime.now(timezone.utc).isoformat())
        assert replay["new_documents"]==replay["new_rows"]==replay["changed_documents"]==0
        print("Persistent insider store: "+json.dumps({"first":first,"replay":replay,"documents":db.execute("SELECT count(*) FROM insider_documents").fetchone()[0],"transactions":db.execute("SELECT count(*) FROM insider_transactions").fetchone()[0]}))

if __name__=="__main__":
    main()
