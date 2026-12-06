"""Experimental freshness comparison; never modifies baseline or risk evidence."""
from datetime import datetime
from opportunity import build

def stamp(value):
    try:
        d=datetime.fromisoformat(value)
        return d if d.tzinfo is not None else None
    except (ValueError,TypeError):
        return None

def reason(item, now):
    if not item:
        return None
    changes=item.get("feed_date_changes")
    if type(changes) is int and changes>0:
        return "feed_date_changed"
    first=stamp(item.get("first_seen_at"))
    if first and first<=now and (now-first).total_seconds()>=4*86400:
        return "observed_at_least_four_days"
    return None

def compare(signals, activity, news, baseline, now):
    by_url={x.get("url"):x for x in news.get("items",[]) if x.get("url")}
    kept=[]
    excluded={}
    for s in signals:
        why=None if s.get("category") in ("risk","insider_buy") else reason(by_url.get(s.get("url")),now)
        if why:
            excluded.setdefault(s["company_id"],[]).append({"category":s["category"],"url":s["url"],"reason":why})
        else:
            kept.append(s)
    shadow={r["company_id"]:r for r in build(kept,activity)}
    result=[]
    for row in baseline:
        key=row["company_id"]
        other=shadow.get(key)
        gross=other["positive_points"] if other else 0
        deduction=row["risk_deduction"]
        score=max(0,min(100,gross-deduction))
        result.append({"company_id":key,"baseline_score":row["score"],"shadow_score":score,
                       "delta":score-row["score"],"positive_points":gross,"risk_deduction":deduction,
                       "has_positive_evidence":other is not None,"excluded":excluded.get(key,[])})
    return {"policy":"experimental_four_day_observation_or_changed_feed_date; unverified dates otherwise retained",
            "candidates":len(result),"changed":sum(r["delta"]!=0 for r in result),
            "excluded_signals":sum(len(r["excluded"]) for r in result),"items":result}
