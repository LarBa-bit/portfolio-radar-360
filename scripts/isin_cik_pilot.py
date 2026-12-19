"""Internal ISIN/CIK relationship pilot; no automatic identity attribution."""
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from wikidata_isin_pilot import ENDPOINT, LIMIT, valid_isin

QUERY = """SELECT DISTINCT ?item ?isin ?cik WHERE {
  ?item wdt:P946 ?isin ; wdt:P5531 ?cik .
} LIMIT 20001"""

def normalize_cik(value):
    text = str(value or "").strip()
    if not re.fullmatch(r"[0-9]{1,10}",text) or not int(text):
        return None
    return text.zfill(10)

def issuer_cik(doc):
    return normalize_cik(doc.findtext("issuer/issuerCik"))

def name_key(value):
    return " ".join(re.sub(r"[^a-z0-9]+"," ",unicodedata.normalize("NFKD",str(value or "")).casefold()).split())

def analyze(data,catalog,filings,insiders):
    rows=data["results"]["bindings"]
    if not isinstance(rows,list) or not rows or len(rows)>=LIMIT:
        raise ValueError("Empty or truncated Wikidata result")
    if catalog.get("status") not in ("ok","cached","stale") or not catalog.get("entries"):
        raise ValueError("ISIN catalog unavailable")
    entries={(x["qid"],x["isin"]):x for x in catalog["entries"]}
    item_ciks, cik_items, pairs = {}, {}, set()
    invalid=0
    for row in rows:
        try:
            uri,isin,cik=(row[k]["value"] for k in ("item","isin","cik"))
            if not isinstance(uri,str) or not re.fullmatch(r"https?://www\.wikidata\.org/entity/Q[1-9][0-9]*",uri) or not valid_isin(isin) or not normalize_cik(cik):
                raise ValueError()
            qid=uri.rsplit("/",1)[-1]
            cik=normalize_cik(cik)
        except (KeyError,TypeError,ValueError):
            invalid+=1
            continue
        item_ciks.setdefault(qid,set()).add(cik)
        cik_items.setdefault(cik,set()).add(qid)
        pairs.add((qid,isin,cik))
    sec_names={}
    for dataset,key in ((filings,"cik"),(insiders,"issuer_cik")):
        for x in dataset.get("items",[]):
            cik=normalize_cik(x.get(key))
            name=name_key(x.get("company"))
            if cik and name:
                sec_names.setdefault(cik,set()).add(name)
    accepted, overlap, agreement, conflicts, outside=0,0,0,0,0
    for qid,isin,cik in pairs:
        if len(item_ciks[qid])!=1 or len(cik_items[cik])!=1:
            conflicts+=1
            continue
        entry=entries.get((qid,isin))
        if not entry:
            outside+=1
            continue
        accepted+=1
        if cik in sec_names:
            overlap+=1
            if any(name_key(n) in sec_names[cik] for n in entry["names"]):
                agreement+=1
    return {"status":"ok","input_rows":len(rows),"invalid_rows":invalid,
        "excluded_ambiguous_relationships":conflicts,"outside_isin_catalog":outside,
        "candidate_relationships":accepted,"overlap_with_sec_cik":overlap,
        "exact_normalized_name_agreement":agreement,"sec_distinct_ciks":len(sec_names),
        "insider_rows_with_issuer_cik":sum(bool(normalize_cik(x.get("issuer_cik"))) for x in insiders.get("items",[]))}

def main():
    try:
        url=ENDPOINT+"?"+urlencode({"query":QUERY,"format":"json"})
        request=Request(url,headers={"Accept":"application/sparql-results+json","User-Agent":"PortfolioRadar360/1.0 (https://github.com/LarBa-bit/portfolio-radar-360)"})
        with urlopen(request,timeout=45) as response:
            raw=response.read(15000001)
        if len(raw)>15000000:
            raise ValueError("Response too large")
        files=[json.loads(Path(p).read_text(encoding="utf-8")) for p in ("isin_candidates.json","filings.json","insider.json")]
        result=analyze(json.loads(raw),*files)
    except Exception as exc:
        result={"status":"unavailable","error":type(exc).__name__}
    print("ISIN/CIK pilot: "+json.dumps(result,sort_keys=True))

def self_test():
    from xml.etree import ElementTree as ET
    assert normalize_cik("123")=="0000000123"
    assert normalize_cik("0000000000") is None
    assert normalize_cik("12345678901") is None
    doc=ET.fromstring("<ownershipDocument><issuer><issuerCik>123</issuerCik></issuer><reportingOwner><reportingOwnerId><rptOwnerCik>999</rptOwnerCik></reportingOwnerId></reportingOwner></ownershipDocument>")
    assert issuer_cik(doc)=="0000000123"
    assert issuer_cik(ET.fromstring("<ownershipDocument/>")) is None
    def row(q,i,c):
        return {k:{"value":v} for k,v in (("item","http://www.wikidata.org/entity/"+q),("isin",i),("cik",c))}
    data={"results":{"bindings":[row("Q1","DE0007030009","123"),row("Q2","DE0006231004","456"),row("Q2","DE0006231004","789")]}}
    catalog={"status":"ok","entries":[{"qid":"Q1","isin":"DE0007030009","names":["Sample A"]},{"qid":"Q2","isin":"DE0006231004","names":["Sample B"]}]}
    result=analyze(data,catalog,{"items":[{"cik":"123","company":"SAMPLE A"}]},{"items":[{"issuer_cik":"0000000123","company":"Sample A"}]})
    assert result["candidate_relationships"]==1 and result["excluded_ambiguous_relationships"]==2
    assert result["overlap_with_sec_cik"]==1 and result["exact_normalized_name_agreement"]==1
    print("ISIN/CIK pilot tests passed")

if __name__=="__main__":
    import sys
    if "--self-test" in sys.argv:
        self_test()
    else:
        main()
