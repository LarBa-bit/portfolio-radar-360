"""Merge same-run aggregate panels, never infer missing transactions."""
import json
from pathlib import Path
from datetime import datetime, timezone, date
from insider_panel import panel, PILOTS

def merge(sec, mar, as_of):
    rows=[]
    for isin, incoming in zip(PILOTS,(sec,mar,None)):
        base=panel(isin,as_of)
        if incoming is not None:
            if set(incoming)!=set(base) or any(incoming[k]!=base[k] for k in ("schema_version","isin","name","source","as_of","risk_rating")):
                raise ValueError("invalid panel identity or schema")
            if incoming["status"] not in ("gray","yellow") or incoming["availability"] not in ("partial","stale","unavailable"):
                raise ValueError("invalid panel status")
            if incoming["data_as_of"] and date.fromisoformat(incoming["data_as_of"])>date.fromisoformat(as_of):
                raise ValueError("future data")
            base=incoming
        rows.append(base)
    return {"schema_version":1,"as_of":as_of,"assessment":"pilot_review_only","companies":rows}

def main():
    sec=json.loads(Path("inputs/sec/insider-panel-sec.json").read_text())
    mar=json.loads(Path("inputs/mar/insider-panel-mar.json").read_text())
    result=merge(sec,mar,datetime.now(timezone.utc).date().isoformat())
    Path("insider-dashboard.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print("Insider dashboard: "+json.dumps(result))

if __name__=="__main__":
    main()
