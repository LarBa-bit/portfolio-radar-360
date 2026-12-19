"""Descriptive candidate counts, not confirmed trades or risk ratings."""
from datetime import date

def review(records, as_of):
    result={}
    excluded={}
    for row in records:
        def skip(reason):
            excluded[reason]=excluded.get(reason,0)+1
        if row["isin"]!="DE0006231004":
            skip("other_or_unresolved_instrument")
            continue
        if row["status"]!="structured_candidate":
            skip("boundary_or_identity_review")
            continue
        if not row["transaction_date"] or not row["publication_date"]:
            skip("missing_date")
            continue
        trade=date.fromisoformat(row["transaction_date"])
        published=date.fromisoformat(row["publication_date"])
        if trade>published or published>as_of:
            skip("date_order_or_future")
            continue
        age=(as_of-trade).days
        for days in (30,90,365):
            if 0<=age<days:
                bucket=result.setdefault(str(days),{})
                category=row["category"]
                bucket[category]=bucket.get(category,0)+1
    windows={str(d):result.get(str(d),{}) for d in (30,90,365)}
    recent=windows["30"]
    status="yellow" if recent.get("purchase",0) or recent.get("sale",0) else "gray"
    return {"as_of":as_of.isoformat(),"isin":"DE0006231004","windows":windows,"excluded":excluded,"status":status,"reason":"explicit_purchase_or_sale_candidate" if status=="yellow" else "insufficient_evidence_for_clearance","coverage":"unverified","assessment":"candidate_counts_review_only","risk_rating":None}
