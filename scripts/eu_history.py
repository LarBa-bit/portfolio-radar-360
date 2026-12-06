"""Rolling EU metadata history; cross-provider matches are review hints only."""
import json
import re
import unicodedata
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from eu_filings import normalize

def merge(current, previous, now):
    rows={}
    invalid=expired=duplicates=0
    for raw in previous+current:
        try:
            if not isinstance(raw,dict):
                raise ValueError("row")
            row=normalize(raw)
            stamp=datetime.fromisoformat(row["published_at"])
        except (ValueError,TypeError,KeyError):
            invalid+=1
            continue
        if not now-timedelta(days=30)<=stamp<=now:
            expired+=1
            continue
        duplicates+=row["id"] in rows
        rows[row["id"]]=row
    items=sorted(rows.values(),key=lambda x:(x["published_at"],x["id"]),reverse=True)
    groups=defaultdict(list)
    for row in items:
        row["possible_duplicates"]=[]
        title=" ".join(re.findall(r"\w+",unicodedata.normalize("NFKC",row["title"]).casefold()))
        if row["isin"] and len(title)>=25:
            groups[(row["isin"],row["type"],title)].append(row)
    links=0
    for group in groups.values():
        for i,a in enumerate(group):
            for b in group[i+1:]:
                if a["source"].casefold()==b["source"].casefold():
                    continue
                if abs(datetime.fromisoformat(a["published_at"])-datetime.fromisoformat(b["published_at"]))>timedelta(days=2):
                    continue
                if len(a["possible_duplicates"])>=10 or len(b["possible_duplicates"])>=10:
                    continue
                a["possible_duplicates"].append(b["id"])
                b["possible_duplicates"].append(a["id"])
                links+=1
    return items,{"window_days":30,"previous_rows":len(previous),"current_rows":len(current),"retained_rows":len(items),"invalid_rows":invalid,"outside_window":expired,"exact_duplicates":duplicates,"possible_pairs":links}

def main():
    output=Path("eu_filings.json")
    path=Path("history/eu_filings.json")
    current=json.loads(output.read_text(encoding="utf-8"))
    previous=[]
    if path.exists():
        try:
            saved=json.loads(path.read_text(encoding="utf-8"))
            if saved.get("schema_version")!=1 or not isinstance(saved.get("items"),list):
                raise ValueError("invalid history schema")
            previous=saved["items"]
        except (OSError,ValueError,TypeError,AttributeError) as exc:
            # Do not silently overwrite an unreadable history.
            raise SystemExit("EU history unreadable: "+type(exc).__name__)
    else:
        current["errors"].append("EU history cache unavailable; starting new history")
    current["items"],current["history"]=merge(current["items"],previous,datetime.now(timezone.utc))
    path.parent.mkdir(parents=True,exist_ok=True)
    payload=json.dumps(current,ensure_ascii=False)
    for target in (path,output):
        tmp=target.with_suffix(".tmp")
        tmp.write_text(payload,encoding="utf-8")
        tmp.replace(target)
    print("EU history: "+json.dumps(current["history"]))

if __name__=="__main__":
    main()
