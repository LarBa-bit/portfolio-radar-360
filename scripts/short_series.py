"""Daily last-reported snapshots; never infer zero or cross-provider totals."""
import json
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from short_positions import analyze
from short_companies import holder_key

def build(items,today,days=90):
    groups=defaultdict(list)
    for row in items:
        groups[(row["source"],row["isin"])].append(row)
    result=[]
    for (source,isin),rows in sorted(groups.items()):
        holders=defaultdict(list)
        for e in analyze(rows):
            holders[holder_key(e["holder"])].append(e)
        series=[]
        for key,events in sorted(holders.items()):
            names={e["holder"] for e in events}
            events.sort(key=lambda e:e["position_date"])
            points=[]
            i=0
            last=None
            for offset in range(days,-1,-1):
                day=(today-timedelta(days=offset)).isoformat()
                while i<len(events) and events[i]["position_date"]<=day:
                    last=events[i];i+=1
                value=None
                if len(names)==1 and last and last["status"]=="public" and last["change"]!="conflicting_reports":
                    value=last["percent"]
                points.append(dict(date=day,value=value,report_date=last["position_date"] if last else None))
            series.append(dict(holder=sorted(names)[0],points=points))
        totals=[]
        for i in range(days+1):
            values=[s["points"][i]["value"] for s in series]
            known=[Decimal(v) for v in values if v is not None]
            total=sum(known,Decimal(0))
            totals.append(dict(date=series[0]["points"][i]["date"],value=str(total) if len(known)==len(values) and known and total<=100 else None,known_holders=len(known),tracked_holders=len(values)))
        result.append(dict(source=source,isin=isin,total=totals,holders=series))
    return result

def main():
    data=json.loads(Path("history/short_positions.json").read_text(encoding="utf-8"))
    if data.get("schema_version")!=1 or not isinstance(data.get("items"),list):
        raise SystemExit("Invalid short history")
    series=build(data["items"],datetime.now(timezone.utc).date())
    Path("short_series.json").write_text(json.dumps(dict(schema_version=1,status=data["status"],series=series),ensure_ascii=False),encoding="utf-8")
    print("Short chart groups: "+str(len(series)))

if __name__=="__main__": main()
