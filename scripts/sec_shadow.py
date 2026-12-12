"""Shadow SEC score for existing research candidates only; never changes live score."""
from collections import defaultdict
from datetime import date
import re

POSITIVE={"Kundenauftrag":("major_order",25),"Umsatzwachstum":("growth",20),
          "Gewinnwachstum":("growth",20),"Prognoseanhebung":("growth",20)}
# Financing, buybacks, mergers and dilution are context dependent; no automatic points.
def apply(rows, filings, directory, today):
    by_cik=defaultdict(set)
    by_ticker=defaultdict(set)
    for entry in directory:
        ticker=entry["ticker"].strip().upper()
        cik=str(entry["cik_str"]).lstrip("0")
        by_cik[cik].add(ticker)
        by_ticker[ticker].add(cik)
    evidence=defaultdict(list)
    for filing in filings.get("items",[]):
        if filing.get('cached_metadata'):
            continue
        cik=str(filing.get("cik","")).lstrip("0")
        tickers=by_cik.get(cik,set())
        if len(tickers)!=1:
            continue
        ticker=next(iter(tickers))
        if len(by_ticker[ticker])!=1:
            continue
        try:
            age=(today-date.fromisoformat(filing["date"])).days
        except (ValueError,TypeError,KeyError):
            continue
        url=filing.get("url","")
        if not 0<=age<=7 or not re.fullmatch(r"https://www\.sec\.gov/Archives/edgar/data/\d+/\d{18}/\d{10}-\d{2}-\d{6}-index\.htm",url):
            continue
        for hint in filing.get("text_analysis",{}).get("hints",[]):
            if hint.get("status")!="Neuheit ungeklärt" or hint.get("label") not in POSITIVE:
                continue
            category,points=POSITIVE[hint["label"]]
            evidence[ticker].append({"category":category,"points":points,"label":hint["label"],"url":url,"date":filing["date"],"document":hint.get("document"),"excerpt":hint.get("excerpt"),"metrics":hint.get("metrics",[]),"possible_duplicates":hint.get("possible_duplicates",[])})
    changed=0
    for row in rows:
        existing={x["evidence"]["category"] for x in row["positive_reasons"]}
        used_urls={x["evidence"].get("url") for x in row["positive_reasons"]+row["risk_reasons"]}
        additions=[]
        # One category per issuer, one bonus per filing, and no known duplicate links.
        for e in sorted(evidence.get(row["company_id"],[]),key=lambda x:(-x["points"],x["url"])):
            if e["category"] in existing or e["url"] in used_urls or e["possible_duplicates"]:
                continue
            existing.add(e["category"])
            used_urls.add(e["url"])
            additions.append(e)
        extra=sum(e["points"] for e in additions)
        score=max(0,min(100,row["positive_points"]+extra-row["risk_deduction"]))
        row["sec_shadow"]={"score":score,"delta":score-row["score"],"extra_points":extra,"reasons":additions}
        changed+=score!=row["score"]
    return {"existing_candidates":len(rows),"changed":changed,"matched_issuers":len(evidence),"mode":"experimental; positive categories only; no live score changes"}

def self_test():
    from copy import deepcopy
    today=date(2026,12,5)
    row={"company_id":"EX","score":15,"positive_points":15,"risk_deduction":0,"positive_reasons":[{"evidence":{"category":"insider_buy","url":"https://example.com/a"}}],"risk_reasons":[]}
    url="https://www.sec.gov/Archives/edgar/data/1/000000000126000001/0000000001-26-000001-index.htm"
    h={"label":"Kundenauftrag","status":"Neuheit ungeklärt"}
    filing={"cik":"1","date":"2026-12-04","url":url,"text_analysis":{"hints":[h]}}
    directory=[{"ticker":"EX","cik_str":1}]
    def run(f=filing,d=directory,r=row):
        x=deepcopy(r)
        apply([x],{"items":[f]},d,today)
        assert x["score"]==r["score"]
        return x["sec_shadow"]
    assert run()["score"]==40
    assert run()["delta"]==25
    assert run(d=[])["delta"]==0
    assert run(d=directory+[{"ticker":"EXB","cik_str":1}])["delta"]==0
    assert run(f=dict(filing,date="2026-11-20"))["delta"]==0
    assert run(f=dict(filing,text_analysis={"hints":[dict(h,status="Bereits bekannt laut Bericht")]}))["delta"]==0
    assert run(f=dict(filing,text_analysis={"hints":[dict(h,possible_duplicates=[{"url":"https://example.com"}])]}))["delta"]==0
    assert run(r=dict(row,positive_reasons=[{"evidence":{"category":"major_order"}}]))["delta"]==0
    assert run(f=dict(filing,text_analysis={"hints":[h,h,dict(h,label="Umsatzwachstum")]}))["extra_points"]==25
    assert run(r=dict(row,score=95,positive_points=95))["score"]==100
    assert run(f=dict(filing,text_analysis={"hints":[dict(h,label="Finanzierung")]}))["delta"]==0
    print("SEC shadow self-test: 11 scenarios passed")

if __name__=="__main__":
    self_test()
