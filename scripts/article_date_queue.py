"""Offline date-check scheduling. No network access; approval list intentionally empty."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

APPROVED_HOSTS=frozenset()
LIMIT=50

def timestamp(value):
    try:
        t=datetime.fromisoformat(value)
        return t if t.utcoffset() is not None else None
    except (ValueError,TypeError): return None

def eligible(url, hosts):
    try:
        u=urlsplit(url)
        return u.scheme=="https" and u.hostname in hosts and not u.username and not u.password and u.port in (None,443) and not any(c.isspace() for c in url)
    except (ValueError,TypeError): return False

def plan(rows, cache, now, hosts=APPROVED_HOSTS, limit=LIMIT):
    candidates={}
    for row in rows:
        url=row.get("url")
        if not isinstance(url,str) or not eligible(url,hosts): continue
        entry=cache.get(url,{})
        if entry.get("status")=="found" and entry.get("published_at"): continue
        retry=timestamp(entry.get("retry_at"))
        if retry and retry>now: continue
        seen=timestamp(row.get("first_seen_at"))
        candidates[url]=(bool(entry), -(seen.timestamp() if seen and seen<=now else 0),url)
    return [x[2] for x in sorted(candidates.values())[:max(0,min(limit,LIMIT))]]

def record(cache,url,result,now):
    previous=cache.get(url,{})
    attempts=previous.get("attempts",0)+1
    entry={**result,"attempts":attempts,"checked_at":now.isoformat()}
    entry["retry_at"]=None if result.get("status")=="found" and result.get("published_at") else (now+timedelta(hours=min(168,24*2**min(attempts-1,3)))).isoformat()
    cache[url]=entry

def main():
    rows=json.loads(Path("history/news.json").read_text(encoding="utf-8"))["items"]
    path=Path("history/article_dates.json")
    cache={}
    if path.exists():
        saved=json.loads(path.read_text(encoding="utf-8"))
        if saved.get("schema_version")!=1 or not isinstance(saved.get("entries"),dict): raise SystemExit("Invalid article date cache")
        cache=saved["entries"]
    now=datetime.now(timezone.utc)
    queue=plan(rows,cache,now)
    # No fetch adapter yet: planning does not count as an attempt.
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"schema_version":1,"entries":cache},ensure_ascii=False),encoding="utf-8")
    tmp.replace(path)
    print("Article date queue: "+json.dumps({"approved_hosts":len(APPROVED_HOSTS),"queued":len(queue),"cached":len(cache),"attempted":0}))
if __name__=="__main__": main()
