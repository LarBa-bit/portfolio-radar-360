"""Rolling short position history, with pre-window anchors and no live sources."""
import json
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from short_positions import normalize, analyze

def merge(current, previous, today):
    groups={}
    invalid=duplicates=0
    for raw in previous+current:
        try:
            if not isinstance(raw,dict): raise ValueError("row")
            row=normalize(raw)
            day=date.fromisoformat(row["position_date"])
            if day>today: raise ValueError("future")
        except (ValueError,TypeError,KeyError):
            invalid+=1
            continue
        key=(row["source"],row["isin"],row["holder"])
        bucket=groups.setdefault(key,{}).setdefault(day,{})
        signature=(row["status"],Decimal(row["percent"]) if row["percent"] is not None else None)
        duplicates+=signature in bucket
        bucket[signature]=row
    retained=[]
    latest=[]
    cutoff=today-timedelta(days=90)
    for days in groups.values():
        old=[d for d in days if d<cutoff]
        anchor=max(old) if old else None
        rows=[row for d in sorted(days) if d>=cutoff or d==anchor for row in days[d].values()]
        retained.extend(rows)
        events=analyze(rows)
        last=dict(events[-1])
        last["age_days"]=(today-date.fromisoformat(last["position_date"])).days
        for n in (7,30):
            target=today-timedelta(days=n)
            candidates=[e for e in events if date.fromisoformat(e["position_date"])<=target]
            base=candidates[-1] if candidates else None
            delta=None
            if base and last["status"]==base["status"]=="public" and last["change"]!="conflicting_reports" and base["change"]!="conflicting_reports":
                # Never bridge an unknown or conflicting interval.
                interval=[e for e in events if base["position_date"]<e["position_date"]<=last["position_date"]]
                if all(e["status"]=="public" and e["change"]!="conflicting_reports" for e in interval):
                    delta=str(Decimal(last["percent"])-Decimal(base["percent"]))
            last["delta_"+str(n)+"d_pp"]=delta
            last["baseline_"+str(n)+"d_date"]=base["position_date"] if base else None
        latest.append(last)
    return retained,latest,dict(window_days=90,invalid_rows=invalid,exact_duplicates=duplicates,retained_rows=len(retained),tracked_positions=len(latest))

def main():
    path=Path("history/short_positions.json")
    previous=[]
    errors=[]
    if path.exists():
        saved=json.loads(path.read_text(encoding="utf-8"))
        if saved.get("schema_version")!=1 or not isinstance(saved.get("items"),list):
            raise SystemExit("Invalid short position history")
        previous=saved["items"]
    else:
        errors.append("History cache unavailable; starting empty")
    items,latest,stats=merge([],previous,datetime.now(timezone.utc).date())
    payload=dict(schema_version=1,status="awaiting_approved_sources",errors=errors,items=items,latest=latest,history=stats)
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload,ensure_ascii=False),encoding="utf-8")
    tmp.replace(path)
    print("Short history: "+json.dumps(stats))

if __name__=="__main__": main()
