"""Per-source, per-ISIN summaries of last reported public short positions."""
import json
from collections import defaultdict, Counter
from decimal import Decimal
from pathlib import Path
import unicodedata

def holder_key(name):
    return " ".join(unicodedata.normalize("NFKC",name).casefold().split())

def summarize(latest, stale_days=30):
    groups=defaultdict(list)
    for row in latest:
        groups[(row["source"],row["isin"])].append(row)
    result=[]
    for (source,isin),rows in sorted(groups.items()):
        holders=defaultdict(list)
        for row in rows:
            holders[holder_key(row["holder"])].append(row)
        included=[]
        conflicts=below=stale=0
        counts=Counter()
        for variants in holders.values():
            # Multiple spellings are not automatically resolved as one identity.
            if len(variants)!=1 or variants[0]["change"]=="conflicting_reports":
                conflicts+=1
                continue
            row=variants[0]
            if row["status"]!="public":
                below+=1
                continue
            included.append(row)
            stale+=row["age_days"]>stale_days
            counts[row["change"]]+=1
        total=sum((Decimal(x["percent"]) for x in included),Decimal(0))
        names=sorted({x["company"] for x in rows})
        result.append(dict(source=source,isin=isin,company=names[0],company_names=names,
            reported_sum_percent=str(total) if included and total<=100 else None,
            sum_exceeds_100=total>100,public_holders=len(included),excluded_conflicts=conflicts,
            below_threshold_holders=below,stale_holders=stale,stale_after_days=stale_days,
            increased=counts["increased"],decreased=counts["decreased"],
            first_observed=counts["first_observed"],public_again=counts["public_again"],
            positions=sorted(included,key=lambda x:Decimal(x["percent"]),reverse=True),
            coverage="last_reported_public_positions_only"))
    return result

def main():
    data=json.loads(Path("history/short_positions.json").read_text(encoding="utf-8"))
    if data.get("schema_version")!=1 or not isinstance(data.get("latest"),list):
        raise SystemExit("Invalid short history")
    companies=summarize(data["latest"])
    # Internal output only; no publication until source rights are approved.
    Path("short_companies.json").write_text(json.dumps(dict(schema_version=1,status=data["status"],companies=companies),ensure_ascii=False),encoding="utf-8")
    print("Short companies: "+str(len(companies)))

if __name__=="__main__": main()
