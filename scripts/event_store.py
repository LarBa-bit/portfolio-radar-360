"""Store public filing events with per-issuer baseline and stable first-seen timestamps."""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

def ingest(db, events, now):
    db.execute("CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, payload TEXT NOT NULL, first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, historical INTEGER NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS baselines(source TEXT, issuer_type TEXT, issuer_id TEXT, PRIMARY KEY(source,issuer_type,issuer_id))")
    stats={"historical":0,"new":0,"known":0,"changed":0}
    with db:
        initialized=set(db.execute("SELECT source,issuer_type,issuer_id FROM baselines"))
        observed=set()
        for e in events:
            scope=(e["source"],e["issuer_id_type"],e["issuer_id"])
            observed.add(scope)
            payload=json.dumps(e,sort_keys=True,ensure_ascii=False)
            old=db.execute("SELECT payload FROM events WHERE id=?",(e["event_id"],)).fetchone()
            if old:
                stats["known"]+=1
                if old[0]!=payload:
                    stats["changed"]+=1
                db.execute("UPDATE events SET payload=?,last_seen=? WHERE id=?",(payload,now,e["event_id"]))
            else:
                historical=scope not in initialized
                stats["historical" if historical else "new"]+=1
                db.execute("INSERT INTO events VALUES (?,?,?,?,?)",(e["event_id"],payload,now,now,int(historical)))
        db.executemany("INSERT OR IGNORE INTO baselines VALUES (?,?,?)",sorted(observed))
    return stats

def main():
    path=Path("filing_events_pilot.json")
    if not path.exists():
        print("Event store: skipped; events unavailable")
        return
    events=json.loads(path.read_text())
    now=datetime.now(timezone.utc).isoformat()
    with sqlite3.connect("filing_events_pilot.sqlite") as db:
        first=ingest(db,events,now)
    with sqlite3.connect("filing_events_pilot.sqlite") as db:
        replay=ingest(db,events,datetime.now(timezone.utc).isoformat())
        total=db.execute("SELECT count(*) FROM events").fetchone()[0]
    assert replay["new"]==0 and replay["historical"]==0 and replay["known"]==len(events)
    print("Event store: "+json.dumps({"first":first,"replay":replay,"stored":total}))

if __name__=="__main__":
    main()
