"""Versioned, aggregate-only interface for the insider review panel."""
from datetime import date

PILOTS={"US0378331005":("Apple","SEC","0000320193"),
        "DE0006231004":("Infineon","MAR","DE0006231004"),
        "DE0007030009":("Rheinmetall","MAR","DE0007030009")}

def panel(isin, as_of, review=None):
    name,source,identity=PILOTS[isin]
    day=date.fromisoformat(as_of)
    result={"schema_version":1,"isin":isin,"name":name,"source":source,
            "as_of":as_of,"data_as_of":None,"status":"gray",
            "availability":"unavailable","coverage":"unverified",
            "reason":"no_validated_review","risk_rating":None,"metrics":None}
    if review is None:
        return result
    key="issuer_cik" if source=="SEC" else "isin"
    if review.get(key)!=identity or isin=="DE0007030009":
        raise ValueError("unsupported review identity")
    observed=date.fromisoformat(review["as_of"])
    if observed>day:
        raise ValueError("future review")
    if review["status"] not in ("gray","yellow") or review.get("risk_rating") is not None:
        raise ValueError("unsupported review status")
    result.update(data_as_of=observed.isoformat(),availability="partial",
                  coverage=review["coverage"],reason=review["reason"],
                  status=review["status"] if observed==day else "gray")
    if observed!=day:
        result.update(availability="stale",reason="review_not_current")
    if source=="SEC":
        result["metrics"]={"kind":"review_observations","review_candidates":review["review_candidates"],"limited_baseline":review["limited_baseline"]}
    else:
        result["metrics"]={"kind":"provisional_candidate_counts","windows":review["windows"],"excluded":review["excluded"]}
    return result
