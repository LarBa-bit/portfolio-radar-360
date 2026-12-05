"""Research prioritization only; not a valuation or trading signal."""
from collections import defaultdict
import re

WEIGHTS = {
    "insider_buy": 15,
    "major_order": 25,
    "growth": 20,
    "innovation": 15,
    "partnership": 10,
}
PENALTIES = {"high": 30, "medium": 15, "low": 5}


def priority(score):
    if score >= 80:
        return "very_high"
    if score >= 60:
        return "interesting"
    if score >= 40:
        return "watch"
    return "low"


def insider_breakdown(activity):
    activity = activity or {}
    roles = [role for buyer in activity.get("buyers", []) for role in buyer.get("roles", [])]
    executive = any(re.fullmatch(r"(?:CEO|CFO|Chief Executive Officer|Chief Financial Officer)(?:\s*[,/&]\s*(?:President|Director|CEO|CFO))*", role.strip(), re.I)
                    or re.fullmatch(r"President\s*[,/&]\s*(?:CEO|CFO)", role.strip(), re.I) for role in roles)
    return {"base": 15, "executive": 5 if executive else 0,
            "repeat": 5 if activity.get("repeat_buyer_count", 0) > 0 else 0,
            "cluster": 10 if activity.get("cluster_within_7_days") and activity.get("buyer_count", 0) >= 2 else 0}


def build(signals, activity=None):
    """Accept normalized evidence with company_id, company, category,
    event_id, url, and optional risk_level. Identity and event matching
    must be performed by the upstream adapter; unknown identities are skipped.
    Each positive category counts once per company; each risk event once.
    """
    groups = defaultdict(list)
    for signal in signals:
        identity = signal.get("company_id")
        event = signal.get("event_id")
        url = signal.get("url")
        if not all(isinstance(v, str) and v.strip() for v in (identity, event, url)):
            continue
        if not url.startswith("https://"):
            continue
        groups[identity.strip().upper()].append(signal)
    results = []
    for identity, entries in groups.items():
        positives = {}
        risks = {}
        for entry in entries:
            category = entry.get("category")
            event = entry["event_id"]
            if category == "risk":
                penalty = PENALTIES.get(entry.get("risk_level"), 0)
                if penalty and penalty > risks.get(event, {}).get("points", 0):
                    risks[event] = {"points": penalty, "evidence": entry}
            elif category in WEIGHTS:
                positives.setdefault(category, {"points": WEIGHTS[category], "evidence": entry})
        if "insider_buy" in positives:
            breakdown = insider_breakdown((activity or {}).get(identity))
            positives["insider_buy"]["points"] = sum(breakdown.values())
            positives["insider_buy"]["breakdown"] = breakdown
        if not positives:
            continue
        # A single event must not earn multiple positive category bonuses.
        unique = {}
        for reason in sorted(positives.values(), key=lambda r: r["points"], reverse=True):
            unique.setdefault(reason["evidence"]["event_id"], reason)
        reasons = list(unique.values())
        gross = sum(r["points"] for r in reasons)
        deduction = sum(r["points"] for r in risks.values())
        score = max(0, min(100, gross - deduction))
        results.append({
            "company_id": identity,
            "company": entries[0].get("company") or identity,
            "score": score,
            "positive_points": gross,
            "risk_deduction": deduction,
            "priority": priority(score),
            "positive_reasons": reasons,
            "risk_reasons": list(risks.values()),
            "status": "research_hint",
        })
    return sorted(results, key=lambda r: (-r["score"], r["company_id"]))
