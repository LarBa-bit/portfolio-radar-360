"""General CC0 Wikidata ISIN candidates, not verified equity identifiers."""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from wikidata_isin_pilot import ENDPOINT, LIMIT, QUERY, valid_isin

CACHE = Path("history/wikidata_isin_catalog.json")
OUTPUT = Path("isin_candidates.json")
MAX_AGE = timedelta(days=7)
REFRESH = timedelta(days=1)
SOURCE = "Wikidata P946 (CC0)"

def normalized(name):
    return " ".join(name.casefold().split())

def build(data):
    rows = data["results"]["bindings"]
    if not isinstance(rows,list) or not rows or len(rows)>=LIMIT:
        raise ValueError("Empty or truncated result")
    pairs, code_items, item_codes, name_items = {}, {}, {}, {}
    rejected = 0
    for row in rows:
        try:
            uri, isin, name = (row[k]["value"] for k in ("item","isin","name"))
            if not isinstance(uri,str) or not re.fullmatch(r"https?://www\.wikidata\.org/entity/Q[1-9][0-9]*",uri):
                raise ValueError()
            if not valid_isin(isin) or not isinstance(name,str) or not 1<=len(name.strip())<=200:
                raise ValueError()
            qid, name = uri.rsplit("/",1)[-1], name.strip()
        except (KeyError,TypeError,ValueError):
            rejected += 1
            continue
        pairs.setdefault((qid,isin),set()).add(name)
        code_items.setdefault(isin,set()).add(qid)
        item_codes.setdefault(qid,set()).add(isin)
        name_items.setdefault(normalized(name),set()).add(qid)
    entries = []
    for (qid,isin),names in sorted(pairs.items()):
        if len(code_items[isin])!=1:
            continue
        entries.append({"qid":qid,"isin":isin,"names":sorted(names),
                        "multiple_isins":len(item_codes[qid])>1,
                        "ambiguous_name":any(len(name_items[normalized(n)])>1 for n in names)})
    return entries, {"input_rows":len(rows),"rejected_rows":rejected,
                     "excluded_conflicting_isins":sum(len(v)>1 for v in code_items.values()),
                     "candidates":len(entries)}

def fetch():
    url=ENDPOINT+"?"+urlencode({"query":QUERY,"format":"json"})
    request=Request(url,headers={"Accept":"application/sparql-results+json",
        "User-Agent":"PortfolioRadar360/1.0 (https://github.com/LarBa-bit/portfolio-radar-360)"})
    with urlopen(request,timeout=45) as response:
        raw=response.read(15000001)
    if len(raw)>15000000:
        raise ValueError("Response too large")
    return json.loads(raw)

def read_cache():
    try:
        data=json.loads(CACHE.read_text(encoding="utf-8"))
        if data.get("schema_version")!=1 or not isinstance(data.get("entries"),list) or not data["entries"]:
            return {}
        date=datetime.fromisoformat(data["source_date"])
        if date.tzinfo is None:
            return {}
        return data
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        return {}

def prepare(previous, now, fetcher=fetch):
    date=datetime.fromisoformat(previous["source_date"]) if previous else None
    age=now-date if date else MAX_AGE+timedelta(days=1)
    if previous and timedelta(0)<=age<REFRESH:
        return {**previous,"status":"cached","attempted_at":now.isoformat()},None
    error=None
    try:
        entries,stats=build(fetcher())
        old_count=len(previous.get("entries",[]))
        if len(entries)<1000 or old_count and abs(len(entries)-old_count)/old_count>0.20:
            raise ValueError("Unusual candidate count")
        result={"schema_version":1,"source":SOURCE,"source_url":"https://www.wikidata.org/wiki/Property:P946",
                "status":"ok","source_date":now.isoformat(),"attempted_at":now.isoformat(),
                "stats":stats,"entries":entries}
        return result,result
    except Exception as exc:
        error=type(exc).__name__
    if previous and timedelta(0)<=age<=MAX_AGE:
        return {**previous,"status":"stale","error":error,"attempted_at":now.isoformat()},None
    return {"schema_version":1,"source":SOURCE,"status":"unavailable","error":error,
            "source_date":None,"attempted_at":now.isoformat(),"entries":[]},None

def main():
    result,updated=prepare(read_cache(),datetime.now(timezone.utc))
    OUTPUT.write_text(json.dumps(result,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    if updated:
        CACHE.parent.mkdir(exist_ok=True)
        CACHE.write_text(json.dumps(updated,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    print("Wikidata candidate catalog: "+json.dumps({k:v for k,v in result.items() if k!="entries"},sort_keys=True))

def self_test():
    def row(qid,isin,name):
        return {k:{"value":v} for k,v in (("item","http://www.wikidata.org/entity/"+qid),("isin",isin),("name",name))}
    rows=[row("Q1","DE0007030009","Sample A"),row("Q1","DE0006231004","Sample A"),
          row("Q2","DE0007030009","Sample A"),row("Q3","DE0007030008","Bad")]
    entries,stats=build({"results":{"bindings":rows}})
    assert len(entries)==1 and entries[0]["isin"]=="DE0006231004"
    assert entries[0]["multiple_isins"] and entries[0]["ambiguous_name"]
    assert stats["excluded_conflicting_isins"]==1 and stats["rejected_rows"]==1
    now=datetime(2026,1,1,tzinfo=timezone.utc)
    cached={"schema_version":1,"source_date":now.isoformat(),"entries":entries}
    def failed():
        raise OSError()
    assert prepare(cached,now+timedelta(hours=1),failed)[0]["status"]=="cached"
    assert prepare(cached,now+timedelta(days=2),failed)[0]["status"]=="stale"
    assert prepare(cached,now+timedelta(days=8),failed)[0]["entries"]==[]
    assert prepare({},now,lambda:{"results":{"bindings":rows}})[0]["status"]=="unavailable"
    print("Wikidata candidate catalog tests passed")

if __name__=="__main__":
    import sys
    if "--self-test" in sys.argv:
        self_test()
    else:
        main()
