"""Isolated MAR candidate store; no confirmed trades or alerts."""
import hashlib
import json

def ingest(db, records, observed_at):
    db.execute("CREATE TABLE IF NOT EXISTS mar_candidates (id TEXT PRIMARY KEY, payload TEXT NOT NULL, first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, historical INTEGER NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS mar_baseline (source TEXT PRIMARY KEY)")
    counts={"historical":0,"newly_observed":0,"known":0,"changed_metadata":0}
    records=list(records)
    if not records:
        raise ValueError("empty snapshot")
    with db:
        baseline=db.execute("SELECT 1 FROM mar_baseline WHERE source=?",("infineon",)).fetchone() is not None
        for row in records:
            raw=row["raw_segment"]
            expected="MAR:infineon:"+hashlib.sha256(raw.encode("utf-8")).hexdigest()
            if row["candidate_id"]!=expected or row["boundary_status"]!="provisional" or row["status"] not in ("structured_candidate","review_required"):
                raise ValueError("invalid candidate")
            payload=json.dumps(row,sort_keys=True,ensure_ascii=False)
            old=db.execute("SELECT payload FROM mar_candidates WHERE id=?",(expected,)).fetchone()
            if old:
                if json.loads(old[0])["raw_segment"]!=raw:
                    raise ValueError("fingerprint collision")
                counts["known"]+=1
                counts["changed_metadata"]+=int(old[0]!=payload)
                db.execute("UPDATE mar_candidates SET payload=?,last_seen=? WHERE id=?",(payload,observed_at,expected))
            else:
                counts["newly_observed" if baseline else "historical"]+=1
                db.execute("INSERT INTO mar_candidates VALUES (?,?,?,?,?)",(expected,payload,observed_at,observed_at,int(not baseline)))
        db.execute("INSERT OR IGNORE INTO mar_baseline VALUES (?)",("infineon",))
    return counts
