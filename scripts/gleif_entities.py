"""Internal, bounded GLEIF entity lookup pilot."""
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.error import HTTPError

def parse(payload, lei):
    record = payload["data"]
    if record["id"] != lei:
        raise ValueError("LEI mismatch")
    attrs = record["attributes"]
    entity = attrs["entity"]
    name = entity["legalName"]["name"]
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Missing legal name")
    return {"lei": lei, "name": name,
            "country": entity.get("legalAddress", {}).get("country"),
            "entity_status": entity.get("status"),
            "registration_status": attrs.get("registration", {}).get("status")}

def reconcile(previous, rows, now):
    records = {k:v for k,v in previous.items() if isinstance(v,dict) and v.get("lei")==k and v.get("name") and v.get("fetched_at")}
    for row in rows:
        records[row["lei"]] = {**row,"fetched_at":now}
    return records

def main():
    cache = Path("history/gleif_entities.json")
    try:
        previous = json.loads(cache.read_text(encoding="utf-8"))
        if not isinstance(previous,dict):
            previous = {}
    except (OSError,ValueError):
        previous = {}
    now = datetime.now(timezone.utc).isoformat()
    source = json.loads(Path("gleif_candidate.json").read_text())
    mapping = source.get("mapping", {}) if source.get("status") == "ok" else {}
    leis = sorted({v for v in mapping.values() if isinstance(v,str) and re.fullmatch(r"[A-Z0-9]{20}",v)})[:5]
    rows, errors = [], []
    for lei in leis:
        try:
            request = Request("https://api.gleif.org/api/v1/lei-records/"+lei,
                              headers={"Accept":"application/json"})
            with urlopen(request, timeout=20) as response:
                raw = response.read(2000001)
            if len(raw)>2000000:
                raise ValueError("Response too large")
            rows.append(parse(json.loads(raw),lei))
        except Exception as exc:
            errors.append({"lei":lei,"error":str(exc)[:150]})
            if isinstance(exc,HTTPError) and exc.code in (403,429):
                break
        time.sleep(1)
    records = reconcile(previous,rows,now)
    fresh = {r["lei"] for r in rows}
    if rows:
        cache.parent.mkdir(exist_ok=True)
        cache.write_text(json.dumps(records,ensure_ascii=False),encoding="utf-8")
    result = {"status":"ok" if leis and len(rows)==len(leis) else "partial" if rows else "unavailable",
              "requested":len(leis),"received":len(rows),"entities":[{**v,"retrieval_status":"fresh" if k in fresh else "cached"} for k,v in sorted(records.items())],"cached":len(records.keys()-fresh),"stored":len(records),"errors":errors}
    Path("gleif_entities.json").write_text(json.dumps(result,ensure_ascii=False),encoding="utf-8")
    print("GLEIF entities: "+json.dumps({k:v for k,v in result.items() if k!="entities"}))

if __name__ == "__main__":
    main()
