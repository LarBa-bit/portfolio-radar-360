"""Experimental linkage of independently verified EU events and short priorities."""
import json
from datetime import datetime, date, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit
from eu_filings import valid_isin

CATEGORIES={"profit_warning","guidance_down","order_cancelled","insolvency"}

def combine(priority, events, now, approved_sources=()):
    result=dict(priority,combined_level=priority["level"],linked_events=[])
    if priority["level"]!="high" or not valid_isin(priority.get("isin")):
        return result
    try:
        dates=[date.fromisoformat(h["position_date"]) for h in priority["qualifying_holders"]]
        if len(set(h["holder"] for h in priority["qualifying_holders"]))<2 or not all(now.date()-timedelta(days=7)<=d<=now.date() for d in dates):
            return result
    except (ValueError,TypeError,KeyError):
        return result
    seen=set()
    for e in events:
        if e.get("source") not in approved_sources or e.get("isin")!=priority["isin"] or e.get("identity_status")!="verified" or e.get("confirmation_status")!="verified_original" or e.get("event_status")!="headline_hint" or e.get("event_direction")!="risk" or e.get("event_category") not in CATEGORIES or e.get("type") not in {"ad_hoc","corporate_news"}:
            continue
        if e.get("possible_duplicates"):
            continue
        try:
            published=datetime.fromisoformat(e["published_at"].replace("Z","+00:00"))
            u=urlsplit(e["url"])
            if published.utcoffset() is None or not now-timedelta(days=7)<=published<=now or not all(abs((published.astimezone(timezone.utc).date()-d).days)<=7 for d in dates):
                continue
            if u.scheme!="https" or not u.hostname or u.username or u.password or any(c.isspace() for c in e["url"]):
                continue
            key=e["event_category"]
            if key in seen: continue
            evidence={k:e[k] for k in ("source","isin","title","url","published_at","event_category")}
        except (ValueError,TypeError,KeyError,AttributeError):
            continue
        seen.add(key)
        result["linked_events"].append(evidence)
    if result["linked_events"]:
        result["combined_level"]="very_high"
    return result

def main():
    p=json.loads(Path("short_priority.json").read_text(encoding="utf-8"))
    e=json.loads(Path("eu_filings.json").read_text(encoding="utf-8"))
    if p.get("schema_version")!=1 or e.get("schema_version")!=1 or not isinstance(p.get("items"),list) or not isinstance(e.get("items"),list):
        raise SystemExit("Invalid linkage inputs")
    # No approved source or original verification adapter exists yet.
    rows=[combine(x,e["items"],datetime.now(timezone.utc)) for x in p["items"]]
    Path("short_combined.json").write_text(json.dumps(dict(schema_version=1,status="experimental_internal",items=rows),ensure_ascii=False),encoding="utf-8")
    print("Short combined priorities: "+str(len(rows))+"; upgraded: "+str(sum(x["combined_level"]=="very_high" for x in rows)))

if __name__=="__main__": main()
