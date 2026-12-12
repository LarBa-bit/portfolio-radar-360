"""Build an internal security directory; issuer links remain unverified."""
import json
from datetime import datetime, timezone
from pathlib import Path
from xetra_directory import load

def build(rows):
    grouped = {}
    for row in rows:
        grouped.setdefault(row["isin"], set()).add(row["name"])
    return [{"security_id": "ISIN:"+isin, "isin": isin,
             "names": sorted(names), "issuer_id": None,
             "mic": "XETR", "source": "Xetra",
             "identity_status": "security_only"}
            for isin, names in sorted(grouped.items())]

def reconcile(securities, error, previous, now):
    old = previous.get("securities", [])
    old_ids = {r["isin"] for r in old}
    new_ids = {r["isin"] for r in securities}
    added = sorted(new_ids - old_ids)
    removed = sorted(old_ids - new_ids)
    unusual = bool(old_ids and (len(added)+len(removed))/len(old_ids) >= 0.10)
    failed = bool(error or not securities)
    status = ("cached" if old else "unavailable") if failed else "quarantined" if unusual else "ok"
    return {"schema_version":1, "attempted_at":now, "status":status,
            "error":error or ("empty source" if failed else None),
            "last_success":now if status=="ok" else previous.get("last_success"),
            "securities":securities if status=="ok" else old,
            "candidate_count":len(securities),
            "added":added if old_ids and not failed else None,
            "removed":removed if old_ids and not failed else None,
            "unusual_change":unusual and not failed}

def main():
    cache = Path("history/company_directory.json")
    try:
        previous = json.loads(cache.read_text(encoding="utf-8"))
        if not isinstance(previous, dict) or not isinstance(previous.get("securities"), list):
            previous = {}
    except (OSError, ValueError):
        previous = {}
    rows, error = load()
    result = reconcile(build(rows), error, previous, datetime.now(timezone.utc).isoformat())
    Path("company_directory.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    if result["status"] == "ok":
        cache.parent.mkdir(exist_ok=True)
        cache.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    print("Company directory: "+json.dumps({k:v for k,v in result.items() if k not in ("securities","added","removed")}))
    print("Directory counts: "+json.dumps({"securities":len(result["securities"]), "added":len(result["added"]) if result["added"] is not None else None,"removed":len(result["removed"]) if result["removed"] is not None else None}))

if __name__ == "__main__":
    main()
