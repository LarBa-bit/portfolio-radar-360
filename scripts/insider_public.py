"""Public website contract; no unapproved source-derived analysis."""
import json
from pathlib import Path
from datetime import datetime, timezone
from insider_panel import panel, PILOTS

def public_placeholder(as_of):
    rows=[panel(isin,as_of) for isin in PILOTS]
    for row in rows:
        row["reason"]="public_feed_not_connected" if row["source"]=="SEC" else "publication_review_pending"
    return {"schema_version":1,"as_of":as_of,"assessment":"public_placeholder","companies":rows}

if __name__=="__main__":
    result=public_placeholder(datetime.now(timezone.utc).date().isoformat())
    Path("insider-dashboard.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
