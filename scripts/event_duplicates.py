"""Suggest possible SEC/news duplicates without merging or changing scores."""
import json, re, sys
from pathlib import Path
from datetime import date
from decimal import Decimal
from difflib import SequenceMatcher

def norm(s):
    return " ".join(re.findall(r"\w+",s.casefold()))

def issuer(s):
    return re.sub(r"(?: (?:inc|corp|corporation|ltd|limited|plc|co))+$","",norm(s))

def day(s):
    try:
        return date.fromisoformat(s[:10])
    except (ValueError,TypeError):
        return None

def money(s):
    out=set()
    for m in re.finditer(r"(US\$|\$|USD\s+|EUR\s+|€|GBP\s+|£)\s*(\d+(?:,\d{3})*(?:\.\d+)?)(?:\s+(million|billion|thousand))?(?![\w,.])",s,re.I):
        currency=m[1].strip().upper()
        # Bare dollar signs are not assumed to be USD.
        currency={"US$":"USD","€":"EUR","£":"GBP"}.get(currency,currency)
        value=Decimal(m[2].replace(",",""))*{"million":1000000,"billion":1000000000,"thousand":1000}.get((m[3] or "").lower(),1)
        out.add((currency,value))
    return out

RULES={
 "Kundenauftrag":r"\b(?:contract|purchase order|supply agreement)\b",
 "Fusion / Übernahme":r"\b(?:merger|acquisition)\b",
 "Finanzierung":r"\b(?:credit agreement|loan agreement|financing)\b",
 "Vertragsbeendigung":r"\b(?:terminat\w*|cancel\w*)\b",
 "Aktienrückkauf":r"\b(?:repurchase|buyback)\b",
 "Kapitalerhöhung":r"\b(?:offering|placement)\b",
}
NEG=r"\b(?:may|might|could|rumou?r|denies|not|potential|proposed|considering|up to|at least|approximately|about)\b"
def match(row,h,article,owners):
    name=issuer(row["company"])
    title=article.get("title","")
    source=article.get("source","")
    if source and title.endswith(" - "+source):
        title=title[:-(len(source)+3)]
    if len(name.split())<2 or len(name)<8 or len(owners.get(name,set()))!=1:
        return None
    if not re.match(re.escape(name)+r"(?!\w)",norm(title)):
        return None
    a,b=day(row["date"]),day(article.get("date",""))
    if not a or not b or abs((a-b).days)>3:
        return None
    rule=RULES.get(h["label"])
    if not rule or not re.search(rule,title,re.I) or re.search(NEG,title,re.I):
        return None
    if h.get("status")!="Neuheit ungeklärt":
        return None
    if h["label"]=="Kundenauftrag" and re.search(r"\b(?:terminat\w*|cancel\w*|lost|loses|merger|loan|credit)\b",title,re.I):
        return None
    metrics=set().union(*(money(m["value"]) for m in h.get("metrics",[]) if m["name"]!="Vertragslaufzeit"))
    amounts=money(title)
    if metrics and amounts and metrics!=amounts:
        return None
    # Compare distinctive words, not just issuer name and event type.
    stop=set(name.split())|set("the a an of to for and in on with company contract agreement million billion thousand new signed awarded wins secured merger acquisition financing".split())
    words=lambda s:{w for w in norm(s).split() if len(w)>=4 and w not in stop and not w.isdigit()}
    shared=words(title)&words(h["excerpt"])
    if len(shared)<2:
        return None
    if not (metrics and metrics==amounts) and SequenceMatcher(None,norm(title),norm(h["excerpt"]),autojunk=False).ratio()<.65:
        return None
    return {"title":title,"url":article["url"],"source":source,"date":article["date"],"reason":"Unternehmen, Ereignisart, Zeitraum und Textmerkmale stimmen überein; manuell prüfen"}

def annotate(filings,news):
    owners={}
    for row in filings["items"]:
        owners.setdefault(issuer(row["company"]),set()).add(str(row["cik"]))
    count=0
    for row in filings["items"]:
        for h in row.get("text_analysis",{}).get("hints",[]):
            matches={}
            for article in news["items"]:
                if not str(article.get("url","")).startswith("https://"):
                    continue
                candidate=match(row,h,article,owners)
                if candidate:
                    matches[candidate["url"]]=candidate
            h["possible_duplicates"]=list(matches.values())[:10]
            count+=len(h["possible_duplicates"])
    filings["duplicate_coverage"]={"possible_links":count,"method":"review only; no merges or scoring"}
    return filings

def self_test():
    row={"company":"Example Robotics Inc","cik":"1","date":"2026-12-04"}
    h={"label":"Kundenauftrag","status":"Neuheit ungeklärt","excerpt":"Example Robotics signed a supply contract worth $125 million for lunar navigation systems.","metrics":[{"name":"Vertragswert","value":"$125 million"}]}
    a={"title":"Example Robotics wins contract for lunar navigation systems worth $125 million","date":"2026-12-04","url":"https://example.com/a"}
    owners={"example robotics":{"1"}}
    assert match(row,h,a,owners)
    assert not match(row,h,dict(a,title=a["title"].replace("125","126")),owners)
    assert not match(row,h,dict(a,date="2026-11-20"),owners)
    assert not match(row,h,dict(a,title=a["title"].replace("Example Robotics","Other Robotics")),owners)
    assert not match(row,h,a,{"example robotics":{"1","2"}})
    assert not match(row,dict(h,status="Bereits bekannt laut Bericht"),a,owners)
    assert not match(row,h,dict(a,title=a["title"].replace("wins","cancels")),owners)
    assert not match(row,h,dict(a,title="Example Robotics wins contract worth $125 million"),owners)
    assert not match(row,h,dict(a,title=a["title"].replace("$125 million","up to $125 million")),owners)
    assert money("USD 1.5 billion")==money("US$ 1500 million")
    assert money("$20 million")!=money("EUR 20 million")
    print("Event duplicate self-test: 11 checks passed")

if __name__=="__main__":
    if "--self-test" in sys.argv:
        self_test()
    else:
        p=Path("filings.json")
        data=annotate(json.loads(p.read_text(encoding="utf-8")),json.loads(Path("history/news.json").read_text(encoding="utf-8")))
        p.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
        print("Event duplicate diagnostics: "+json.dumps(data["duplicate_coverage"]))
