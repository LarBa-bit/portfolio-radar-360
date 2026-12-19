"""Internal Wikidata ISIN coverage pilot. No watchlist data is requested or published."""
import json
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ENDPOINT = "https://query.wikidata.org/sparql"
LIMIT = 20001
QUERY = """SELECT DISTINCT ?item ?isin ?name WHERE {
  ?item wdt:P946 ?isin ; rdfs:label ?name .
  FILTER(LANG(?name) = "en")
} LIMIT 20001"""

def valid_isin(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", value):
        return False
    digits = "".join(str(ord(c)-55) if c.isalpha() else c for c in value)
    total = 0
    for i, c in enumerate(reversed(digits)):
        n = int(c) * (2 if i % 2 else 1)
        total += n // 10 + n % 10
    return total % 10 == 0

def analyze(data):
    rows = data["results"]["bindings"]
    if not isinstance(rows, list) or not rows or len(rows) > LIMIT:
        raise ValueError("Unexpected result count")
    items, names, codes = {}, {}, {}
    rejected = 0
    def field(row, key):
        value = row.get(key, {})
        return value.get("value", "") if isinstance(value, dict) else ""
    for row in rows:
        if not isinstance(row, dict):
            rejected += 1
            continue
        item, isin, name = (field(row,k) for k in ("item","isin","name"))
        if not isinstance(item,str) or not re.fullmatch(r"https?://www\.wikidata\.org/entity/Q[1-9][0-9]*",item) or not valid_isin(isin) or not isinstance(name,str) or not name.strip():
            rejected += 1
            continue
        qid = item.rsplit("/",1)[-1]
        items.setdefault(qid,set()).add(isin)
        names.setdefault(" ".join(name.casefold().split()),set()).add(qid)
        codes.setdefault(isin,set()).add(qid)
    if not items:
        raise ValueError("No valid ISIN records")
    return {"status":"sample_limit" if len(rows)==LIMIT else "ok",
            "rows":len(rows),"valid_items":len(items),"unique_isins":len(codes),
            "items_with_multiple_isins":sum(len(v)>1 for v in items.values()),
            "ambiguous_names":sum(len(v)>1 for v in names.values()),
            "isins_on_multiple_items":sum(len(v)>1 for v in codes.values()),
            "rejected_rows":rejected}

def probe():
    url = ENDPOINT + "?" + urlencode({"query":QUERY,"format":"json"})
    request = Request(url,headers={"Accept":"application/sparql-results+json",
       "User-Agent":"PortfolioRadar360/1.0 (https://github.com/LarBa-bit/portfolio-radar-360)"})
    try:
        with urlopen(request,timeout=45) as response:
            raw = response.read(15000001)
        if len(raw)>15000000:
            raise ValueError("Response too large")
        return analyze(json.loads(raw))
    except Exception as exc:
        return {"status":"unavailable","error":type(exc).__name__}

def self_test():
    assert valid_isin("DE0007030009") and not valid_isin("DE0007030008")
    def row(qid,isin,name):
        return {k:{"value":v} for k,v in (("item","http://www.wikidata.org/entity/"+qid),("isin",isin),("name",name))}
    rows=[row("Q1","DE0007030009","Sample A"),row("Q1","DE0006231004","Sample A"),
          row("Q2","DE0007030009","Sample A"),row("Q3","DE0007030008","Bad")]
    result=analyze({"results":{"bindings":rows}})
    assert result=={"status":"ok","rows":4,"valid_items":2,"unique_isins":2,
                    "items_with_multiple_isins":1,"ambiguous_names":1,
                    "isins_on_multiple_items":1,"rejected_rows":1}, result
    try:
        analyze({"results":{"bindings":[]}})
    except ValueError:
        pass
    else:
        raise AssertionError("Empty result accepted")
    print("Wikidata ISIN pilot tests passed")

if __name__=="__main__":
    import sys
    if "--self-test" in sys.argv:
        self_test()
    else:
        print("Wikidata ISIN pilot: "+json.dumps(probe(),sort_keys=True))
