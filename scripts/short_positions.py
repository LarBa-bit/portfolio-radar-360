"""Provider-neutral public short position reports. No live collection."""
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit
from eu_filings import valid_isin

def normalize(raw):
    def field(k):
        v=raw.get(k)
        if not isinstance(v,str) or not v.strip() or len(v)>2048:
            raise ValueError(k)
        return v.strip()
    source,holder,company,isin,url=(field(k) for k in ("source","holder","company","isin","url"))
    if not valid_isin(isin): raise ValueError("isin")
    u=urlsplit(url)
    if u.scheme!="https" or not u.hostname or u.username or u.password or any(c.isspace() for c in url):
        raise ValueError("url")
    day=date.fromisoformat(field("position_date"))
    if day>datetime.now(timezone.utc).date(): raise ValueError("future date")
    status=field("status")
    if status not in {"public","below_threshold"}: raise ValueError("status")
    value=raw.get("percent")
    try:
        if isinstance(value,bool): raise ValueError("percent")
        p=Decimal(str(value)) if value is not None else None
        if p is not None and (not p.is_finite() or not 0<=p<=100): raise ValueError("percent")
        if status=="public" and (p is None or p<Decimal("0.5")): raise ValueError("threshold")
        if status=="below_threshold" and p is not None and p>=Decimal("0.5"): raise ValueError("threshold")
    except InvalidOperation as exc:
        raise ValueError("percent") from exc
    return dict(source=source,holder=holder,company=company,isin=isin,url=url,position_date=day.isoformat(),status=status,percent=str(p) if p is not None else None)

def analyze(raw_rows):
    """Compare reported positions within a single source, never sum across sources."""
    groups={}
    for raw in raw_rows:
        row=normalize(raw)
        key=(row["source"],row["isin"],row["holder"])
        groups.setdefault(key,{}).setdefault(row["position_date"],[]).append(row)
    result=[]
    for days in groups.values():
        previous=None
        for day,reports in sorted(days.items()):
            values={(x["status"],Decimal(x["percent"]) if x["percent"] is not None else None) for x in reports}
            if len(values)!=1:
                result.append(dict(reports[0],change="conflicting_reports",delta_pp=None))
                previous=None
                continue
            row=reports[0]
            p=Decimal(row["percent"]) if row["percent"] is not None else None
            delta=None
            if row["status"]=="below_threshold":
                change="below_threshold"
            elif previous is None:
                change="first_observed"
            elif previous["status"]=="below_threshold":
                change="public_again"
            else:
                delta=p-Decimal(previous["percent"])
                change="increased" if delta>0 else "decreased" if delta<0 else "unchanged"
            result.append(dict(row,change=change,delta_pp=str(delta) if delta is not None else None))
            previous=row
    return result
