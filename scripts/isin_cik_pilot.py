"""ISIN/CIK relationship candidates; no automatic identity attribution."""
import json
import re
import unicodedata
from pathlib import Path
from datetime import datetime, timezone, timedelta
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

# Variant evidence is deliberately distinct from exact name evidence.
# Do not remove substantive terms such as group, holdings, class, bank or finance.
LEGAL_SUFFIXES = (
    "public limited company","limited liability company","co ltd","company limited",
    "incorporated","corporation","limited","inc","corp","ltd","plc","llc","llp",
    "gmbh","ag","se","sa","nv","lp","co","company","s a","n v","p l c","l l c",
)
SEC_JURISDICTIONS = set("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split())

def variant_key(value):
    raw=str(value or "").strip()
    # Only remove explicitly delimited SEC state suffixes, never arbitrary words.
    match=re.search(r"\s*/([A-Z]{2})/\s*$",raw,re.I)
    if match and match.group(1).upper() in SEC_JURISDICTIONS:
        raw=raw[:match.start()]
    raw=unicodedata.normalize("NFKD",raw.casefold())
    raw="".join(c for c in raw if not unicodedata.combining(c)).replace("&"," and ")
    key=" ".join(re.sub(r"[^a-z0-9]+"," ",raw).split())
    while True:
        suffix=next((x for x in LEGAL_SUFFIXES if key.endswith(" "+x)),None)
        if suffix is None:
            break
        key=key[:-len(suffix)].strip()
    return key if sum(c.isalpha() for c in key)>=5 else ""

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
    sec_names,sec_variants,variant_ciks,catalog_variants={},{},{},{}
    exact_ciks,catalog_exact={},{}
    links=[]
    for entry in catalog["entries"]:
        for name in entry["names"]:
            exact=name_key(name)
            if exact:
                catalog_exact.setdefault(exact,set()).add(entry["qid"])
            key=variant_key(name)
            if key:
                catalog_variants.setdefault(key,set()).add(entry["qid"])
    for dataset,key in ((filings,"cik"),(insiders,"issuer_cik")):
        for x in dataset.get("items",[]):
            cik=normalize_cik(x.get(key))
            name=name_key(x.get("company"))
            if cik and name:
                sec_names.setdefault(cik,set()).add(name)
                exact_ciks.setdefault(name,set()).add(cik)
                key_variant=variant_key(x.get("company"))
                if key_variant:
                    sec_variants.setdefault(cik,set()).add(key_variant)
                    variant_ciks.setdefault(key_variant,set()).add(cik)
    accepted, overlap, agreement, conflicts, outside=0,0,0,0,0
    variants, ambiguous_variants, unmatched, ambiguous_exact=0,0,0,0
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
            exact={name_key(n) for n in entry["names"]} & sec_names[cik]
            if exact:
                agreement+=1
                if any(exact_ciks.get(k)=={cik} and catalog_exact.get(k)=={qid} for k in exact):
                    links.append({"qid":qid,"isin":isin,"cik":cik,"evidence":"exact_name"})
                else:
                    ambiguous_exact+=1
                continue
            common={variant_key(n) for n in entry["names"]} & sec_variants.get(cik,set())
            unique={k for k in common if variant_ciks.get(k)=={cik} and catalog_variants.get(k)=={qid}}
            if unique:
                variants+=1
                links.append({"qid":qid,"isin":isin,"cik":cik,"evidence":"legal_name_variant"})
            elif common:
                ambiguous_variants+=1
            else:
                unmatched+=1
    return {"status":"ok","input_rows":len(rows),"invalid_rows":invalid,
        "excluded_ambiguous_relationships":conflicts,"outside_isin_catalog":outside,
        "candidate_relationships":accepted,"overlap_with_sec_cik":overlap,
        "exact_normalized_name_agreement":agreement,
        "unique_legal_name_variant_agreement":variants,
        "ambiguous_name_variant_agreement":ambiguous_variants,
        "no_name_agreement":unmatched,"ambiguous_exact_name_agreement":ambiguous_exact,
        "links":sorted(links,key=lambda x:(x["isin"],x["cik"])),"sec_distinct_ciks":len(sec_names),
        "insider_rows_with_issuer_cik":sum(bool(normalize_cik(x.get("issuer_cik"))) for x in insiders.get("items",[]))}

CACHE=Path("history/isin_cik_query.json")
OUTPUT=Path("isin_cik_candidates.json")

def fetch_relationships():
    url=ENDPOINT+"?"+urlencode({"query":QUERY,"format":"json"})
    request=Request(url,headers={"Accept":"application/sparql-results+json","User-Agent":"PortfolioRadar360/1.0 (https://github.com/LarBa-bit/portfolio-radar-360)"})
    with urlopen(request,timeout=45) as response:
        raw=response.read(15000001)
    if len(raw)>15000000:
        raise ValueError("Response too large")
    result=json.loads(raw)
    rows=result["results"]["bindings"]
    if not isinstance(rows,list) or not 1<=len(rows)<LIMIT:
        raise ValueError("Empty or truncated result")
    return result

def get_relationships(now):
    try:
        cached=json.loads(CACHE.read_text(encoding="utf-8"))
        age=now-datetime.fromisoformat(cached["source_date"])
        rows=cached["data"]["results"]["bindings"]
        if timedelta(0)<=age<timedelta(days=1) and isinstance(rows,list) and 1<=len(rows)<LIMIT:
            return cached["data"],cached["source_date"],"cached"
    except (OSError,ValueError,TypeError,KeyError):
        pass
    data=fetch_relationships()
    source_date=now.isoformat()
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps({"source_date":source_date,"data":data}),encoding="utf-8")
    return data,source_date,"ok"

def public_candidates(data,catalog,filings,now,source_date):
    # The market-wide filings sample alone supports public candidates.
    # Targeted insider sampling can depend on configuration and must not
    # affect the selection of entries in the public catalog.
    if catalog.get("status") not in ("ok","cached") or not filings.get("successful_indexes"):
        raise ValueError("Current general market evidence unavailable")
    age=now-datetime.fromisoformat(catalog["source_date"])
    if not timedelta(0)<=age<=timedelta(days=7):
        raise ValueError("ISIN catalog date invalid")
    filing_age=now-datetime.fromisoformat(filings["updated"])
    if not timedelta(0)<=filing_age<=timedelta(days=1):
        raise ValueError("SEC filing data date invalid")
    public_filings={"items":[x for x in filings.get("items",[]) if not x.get("cached_metadata")]}
    result=analyze(data,catalog,public_filings,{"items":[]})
    links=result["links"]
    return {"schema_version":1,"status":"ok" if links else "unavailable",
            "source":"Wikidata P946/P5531; SEC market-wide filing metadata",
            "source_date":source_date,"catalog_source_date":catalog["source_date"],
            "sec_source_date":filings["updated"],"updated":now.isoformat(),
            "evidence_scope":"issuer_candidate_only","entries":links}

def main():
    now=datetime.now(timezone.utc)
    result={"status":"unavailable"}
    public={"schema_version":1,"status":"unavailable","updated":now.isoformat(),"entries":[]}
    try:
        data,source_date,query_status=get_relationships(now)
        files=[json.loads(Path(p).read_text(encoding="utf-8")) for p in ("isin_candidates.json","filings.json","insider.json")]
        result=analyze(data,*files)
        result["query_status"]=query_status
        public=public_candidates(data,files[0],files[1],now,source_date)
    except Exception as exc:
        public["error"]=type(exc).__name__
        if result["status"]!="ok":
            result["error"]=type(exc).__name__
    OUTPUT.write_text(json.dumps(public,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    summary={k:v for k,v in result.items() if k!="links"}
    summary.update({"public_status":public["status"],"public_candidates":len(public["entries"])})
    print("ISIN/CIK pilot: "+json.dumps(summary,sort_keys=True))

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
    assert variant_key("Example Corporation /DE/")==variant_key("Example Inc.")
    assert variant_key("Example Holdings")!=variant_key("Example")
    assert variant_key("Example Bank")!=variant_key("Example Financial")
    assert not variant_key("ABC Inc")
    assert variant_key("Müller GmbH")==variant_key("Muller AG")
    variant_data={"results":{"bindings":[row("Q1","DE0007030009","123")]}}
    variant_catalog={"status":"ok","entries":[{"qid":"Q1","isin":"DE0007030009","names":["Example Inc."]}]}
    sec={"items":[{"cik":"123","company":"EXAMPLE CORPORATION /DE/"}]}
    check=analyze(variant_data,variant_catalog,sec,{"items":[]})
    assert check["exact_normalized_name_agreement"]==0 and check["unique_legal_name_variant_agreement"]==1
    sec["items"].append({"cik":"999","company":"Example AG"})
    check=analyze(variant_data,variant_catalog,sec,{"items":[]})
    assert check["unique_legal_name_variant_agreement"]==0 and check["ambiguous_name_variant_agreement"]==1
    variant_catalog["entries"].append({"qid":"Q2","isin":"DE0006231004","names":["Example LLC"]})
    check=analyze(variant_data,variant_catalog,{"items":[{"cik":"123","company":"Example Corp"}]},{"items":[]})
    assert check["ambiguous_name_variant_agreement"]==1
    assert result["links"]==[{"qid":"Q1","isin":"DE0007030009","cik":"0000000123","evidence":"exact_name"}]
    assert check["links"]==[]
    now=datetime(2026,1,1,tzinfo=timezone.utc)
    catalog.update({"source_date":now.isoformat()})
    filings={"updated":now.isoformat(),"successful_indexes":1,"items":[{"cik":"123","company":"SAMPLE A"}]}
    public=public_candidates(data,catalog,filings,now,now.isoformat())
    assert len(public["entries"])==1 and public["evidence_scope"]=="issuer_candidate_only"
    filings["items"][0]["cached_metadata"]=True
    assert public_candidates(data,catalog,filings,now,now.isoformat())["entries"]==[]
    print("ISIN/CIK pilot tests passed")

if __name__=="__main__":
    import sys
    if "--self-test" in sys.argv:
        self_test()
    else:
        main()
