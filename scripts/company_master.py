"""Maintain internal issuer links with explicit source freshness."""
import json
from pathlib import Path

def merge(directory, candidate, previous):
    rows = directory["securities"]
    wanted = {r["isin"] for r in rows}
    old = previous.get("mapping", {})
    new = candidate.get("mapping", {})
    common = wanted & old.keys()
    changes = sum(new.get(k)!=old[k] for k in common)
    unusual = bool(common and changes/len(common)>=0.10)
    fresh = candidate.get("status")=="ok" and directory["status"]=="ok" and bool(new) and not unusual and candidate.get("source_date","")>=previous.get("source_date","")
    accepted = {"mapping":new,"source_date":candidate["source_date"]} if fresh else previous
    mapping = accepted.get("mapping", {})
    # Do not expose a cached link contradicted or omitted by a successful candidate.
    usable = {k:v for k,v in mapping.items() if k in wanted and
              (fresh or candidate.get("status")!="ok" or new.get(k)==v)}
    status = "ok" if fresh else "quarantined" if unusual and candidate.get("status")=="ok" else "cached" if mapping else "unavailable"
    output = {"status":status,"source_date":accepted.get("source_date"),
              "directory_status":directory["status"],"securities":[
        {**r,"issuer_id":"LEI:"+usable[r["isin"]] if r["isin"] in usable else None,
         "lei":usable.get(r["isin"]),
         "identity_status":("source_linked" if fresh else "cached_link") if r["isin"] in usable else "security_only"}
        for r in rows]}
    return output, accepted

def main():
    cache=Path("history/gleif_mapping.json")
    try:
        previous=json.loads(cache.read_text())
    except (OSError,ValueError):
        previous={}
    directory=json.loads(Path("company_directory.json").read_text())
    candidate=json.loads(Path("gleif_candidate.json").read_text())
    output,accepted=merge(directory,candidate,previous)
    Path("company_master.json").write_text(json.dumps(output),encoding="utf-8")
    if output["status"]=="ok":
        cache.parent.mkdir(exist_ok=True)
        cache.write_text(json.dumps(accepted),encoding="utf-8")
    linked=sum(bool(r["lei"]) for r in output["securities"])
    print("Company master: "+json.dumps({"status":output["status"],"source_date":output["source_date"],"linked":linked,"total":len(output["securities"])}))

if __name__=="__main__":
    main()
