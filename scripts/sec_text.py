"""Conservative evidence extraction from primary 8-K documents; no scoring."""
import json, os, re, sys, time
from pathlib import Path
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from urllib.error import HTTPError

RULES = [
 ("Vertragsbeendigung", r"\b(?:terminated|cancelled|canceled)\s+(?:its |the |a |an )?(?:customer |supply |sales |material )?(?:agreement|contract|purchase order)\b"),
 ("Umsatzwachstum", r"\b(?:net )?(?:revenue|revenues|sales) (?:increased|grew|rose) (?:by )?\d+(?:\.\d+)?\s*(?:%|percent)"),
 ("Gewinnwachstum", r"\b(?:net income|net profit|earnings per share) (?:increased|grew|rose) (?:by )?\d+(?:\.\d+)?\s*(?:%|percent)"),
 ("Aktienrückkauf", r"\b(?:approved|authorized|announced)\s+(?:a |an |the )?(?:new )?(?:share|stock) repurchase (?:program|authorization)\b"),
 ("Kapitalerhöhung", r"\b(?:completed|closed)\s+(?:a |an |the )?(?:public |registered direct |private )?(?:offering|placement) of (?:its )?(?:common stock|ordinary shares)\b"),
 ("Fusion / Übernahme", r"\b(?:entered into|signed|executed)\s+(?:an? |the )?(?:agreement and plan of merger|merger agreement|acquisition agreement|stock purchase agreement)\b"),
 ("Finanzierung", r"\b(?:entered into|signed|executed)\s+(?:an? |the )?(?:new )?(?:credit agreement|loan agreement|financing agreement|credit facility)\b"),
 ("Kundenauftrag", r"\b(?:was awarded|has been awarded|received|secured|signed|entered into)\s+(?:an? |the )?(?:new )?(?:customer contract|supply contract|supply agreement|purchase order|sales contract)\b"),
 ("Vertrag – Art unklar", r"\b(?:entered into|was awarded|has been awarded|signed)\s+(?:an? |the )?(?:new )?(?:contract|agreement)\b"),
 ("Prognoseanhebung", r"\b(?:raised|increased|is raising)\s+(?:its |our |the )?(?:full.year )?(?:revenue |earnings )?(?:guidance|outlook)\b"),
 ("Prognosesenkung", r"\b(?:lowered|reduced|is lowering)\s+(?:its |our |the )?(?:full.year )?(?:revenue |earnings )?(?:guidance|outlook)\b"),
 ("Liquiditätsrisiko", r"\bsubstantial doubt about (?:the |our )?(?:company.s |ability to )?.{0,80}continue as a going concern\b"),
 ("Restrukturierungskosten", r"\b(?:restructuring|impairment) (?:charges|costs|expenses)\b"),
]
DESCRIPTIONS = {
 "Vertragsbeendigung": "Der Text enthält einen Hinweis auf die Beendigung eines Vertrags.",
 "Umsatzwachstum": "Der Text nennt einen prozentualen Umsatzanstieg.",
 "Gewinnwachstum": "Der Text nennt einen prozentualen Anstieg einer Gewinnkennzahl.",
 "Aktienrückkauf": "Der Text weist auf ein angekündigtes oder genehmigtes Rückkaufprogramm hin.",
 "Kapitalerhöhung": "Der Text weist auf eine abgeschlossene Aktienplatzierung hin.",
 "Fusion / Übernahme": "Der Text weist auf eine Fusions- oder Übernahmevereinbarung hin.",
 "Finanzierung": "Der Text weist auf eine Finanzierungsvereinbarung hin.",
 "Kundenauftrag": "Der Text weist auf einen Kunden- oder Liefervertrag hin.",
 "Vertrag – Art unklar": "Eine Vereinbarung wurde erkannt; ihre Art ist nicht eindeutig.",
 "Prognoseanhebung": "Der Text weist auf eine angehobene Prognose hin.",
 "Prognosesenkung": "Der Text weist auf eine gesenkte Prognose hin.",
 "Liquiditätsrisiko": "Der Text enthält Hinweise auf Zweifel an der Unternehmensfortführung.",
 "Restrukturierungskosten": "Der Text erwähnt Restrukturierungs- oder Wertminderungskosten.",
}
class Body(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.hidden = [], 0
    def handle_starttag(self, tag, attrs):
        if tag in ("script","style","ix:hidden","head"):
            self.hidden += 1
        if tag in ("p","div","br","tr"):
            self.parts.append("\n")
    def handle_endtag(self, tag):
        if tag in ("script","style","ix:hidden","head"):
            self.hidden = max(0,self.hidden-1)
        if tag in ("p","div","tr"):
            self.parts.append("\n")
    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)
# Only explicit grammatical links to the matched event are accepted.
MONEY = r"(?:US\$|\$|USD\s+|EUR\s+|€|GBP\s+|£)\s*\d+(?:,\d{3})*(?:\.\d+)?(?:\s+(?:million|billion|thousand))?"
def metrics_for(label, matched, tail):
    metrics = []
    def add(name, value):
        metrics.append({"name":name,"value":value})
    if label in ("Umsatzwachstum","Gewinnwachstum"):
        pct = re.search(r"\d+(?:\.\d+)?\s*(?:%|percent)",matched,re.I)
        if pct:
            add("Wachstumsrate",pct.group())
        return metrics
    # Stop at sentence boundaries, preserving decimal points.
    tail = re.split(r"(?<!\d)\.(?=\s|$)|(?<=\d)\.(?=\s|$)|[;!?]",tail,maxsplit=1)[0]
    if re.search(r"\b(?:up to|at least|approximately|about|between|subject to|potential|may|could|excluding|including|or)\b",tail,re.I):
        return metrics
    names = {"Kundenauftrag":"Vertragswert","Finanzierung":"Finanzierungsbetrag",
             "Aktienrückkauf":"Rückkaufvolumen","Kapitalerhöhung":"Platzierungsvolumen"}
    if label not in names:
        return metrics
    amount = re.match(r"\s+(?:for|worth|valued at|in the amount of|of|with a total value of)\s+("+MONEY+r")(?![\w,.])",tail,re.I)
    all_money = re.findall(MONEY,tail,re.I)
    if amount and len(all_money)==1 and not re.search(r"^\s*(?:per\b|/|[-–—]|to\b|and\b)",tail[amount.end():],re.I):
        add(names[label],amount.group(1))
    if label=="Kundenauftrag":
        duration=re.match(r"\s+(?:for a term of|with a term of)\s+(\d+\s+(?:years?|months?))\b",tail,re.I)
        if not duration and amount and metrics:
            duration=re.match(r"\s+(?:over|with a term of)\s+(\d+\s+(?:years?|months?))\b",tail[amount.end():],re.I)
        if duration:
            add("Vertragslaufzeit",duration.group(1))
    return metrics

def extract(html, exhibit=False):
    parser = Body()
    parser.feed(html)
    text = " ".join(" ".join(parser.parts).split())
    if len(text) < 100 or (not exhibit and not re.search(r"\b(?:form\s+8-k|item\s+\d\.\d{2})\b", text, re.I)):
        raise ValueError("Document not recognized")
    results = []
    for label, pattern in RULES:
        for m in re.finditer(pattern,text,re.I):
            excerpt = text[max(0,m.start()-110):min(len(text),m.end()+180)]
            if re.search(r"\b(?:may|might|could|would|if|not|never|no longer|expects? to|plans? to)\b",excerpt,re.I):
                continue
            if label == "Vertrag – Art unklar" and re.search(r"\b(?:merger|acquisition|credit|loan|financing|customer contract|supply agreement|supply contract|sales contract)\b", excerpt, re.I):
                continue
            prior = text[max(0,m.start()-350):m.start()]
            historical = bool(re.search(r"\b(?:as previously (?:disclosed|announced|reported)|previously (?:disclosed|announced|reported)|as disclosed in)\b",prior,re.I))
            status = "Bereits bekannt laut Bericht" if historical else "Neuheit ungeklärt"
            amounts = re.findall(r"(?:US\$|\$)\s?\d[\d,.]*(?:\s?(?:million|billion|thousand))?",excerpt,re.I)
            results.append({"label":label,"summary":DESCRIPTIONS[label],"status":status,"excerpt":excerpt,"amounts":list(dict.fromkeys(amounts)),"metrics":metrics_for(label,m.group(),text[m.end():m.end()+180])})
            break
    return results

def primary_document(raw, form):
    for doc in re.findall(r"<DOCUMENT>(.*?)</DOCUMENT>",raw,re.S|re.I):
        kind = re.search(r"<TYPE>\s*([^\r\n<]+)",doc,re.I)
        body = re.search(r"<TEXT>(.*?)</TEXT>",doc,re.S|re.I)
        if kind and body and kind.group(1).strip().upper()==form:
            return body.group(1)
    raise ValueError("Primary document missing")

def analyze_submission(raw, form, source):
    hints = extract(primary_document(raw, form))
    for h in hints:
        h["document"] = "Hauptbericht"
    exhibits, skipped, seen = 0, 0, set()
    for doc in re.findall(r"<DOCUMENT>(.*?)</DOCUMENT>", raw, re.S|re.I):
        kind = re.search(r"<TYPE>\s*([^\r\n<]+)", doc, re.I)
        if not kind or not re.fullmatch(r"EX-99(?:\.\d+)?", kind.group(1).strip(), re.I):
            continue
        body = re.search(r"<TEXT>(.*?)</TEXT>", doc, re.S|re.I)
        filename = re.search(r"<FILENAME>\s*([^\r\n<]+)", doc, re.I)
        name = filename.group(1).strip() if filename else ""
        if not body or not re.fullmatch(r"[A-Za-z0-9_.-]+\.(?:html?|txt)", name, re.I) or exhibits >= 5:
            skipped += 1
            continue
        if name in seen:
            continue
        seen.add(name)
        try:
            found = extract(body.group(1), exhibit=True)
        except ValueError:
            skipped += 1
            continue
        exhibits += 1
        for h in found:
            h["document"] = kind.group(1).strip() + " · " + name
            hints.append(h)
    return {"hints": hints, "source": source, "exhibits": exhibits, "exhibits_skipped": skipped}

def main():
    path=Path("filings.json")
    data=json.loads(path.read_text(encoding="utf-8"))
    cache=Path("history/sec_text.json")
    try:
        previous=json.loads(cache.read_text(encoding="utf-8"))
    except (OSError,ValueError):
        previous={}
    if not isinstance(previous,dict):
        previous={}
    targets=[x for x in data["items"] if x.get("events") and any(e["code"]!="9.01" for e in x["events"])]
    saved,errors,attempts={},[],0
    skipped_large={}
    for row in targets:
        url=row['url']
        if isinstance(previous.get(url),dict) and previous[url].get('skipped_large') is True:
            skipped_large[url]=previous[url]
            row['text_skip']='Größenlimit überschritten – nicht analysiert'
    agent=os.environ.get("SEC_USER_AGENT","").strip()
    for row in targets:
        url=row["url"]
        if isinstance(previous.get(url),dict) and url not in skipped_large:
            saved[url]=previous[url]
            row["text_analysis"]=saved[url]
    for row in targets:
        url=row["url"]
        if url in saved or url in skipped_large or attempts>=20 or not agent or data.get('access_blocked') or row.get('cached_metadata'):
            continue
        match=re.fullmatch(r"https://www\.sec\.gov/Archives/edgar/data/(\d+)/\d{18}/(\d{10}-\d{2}-\d{6})-index\.htm",url)
        if not match:
            continue
        folder, accession=match.groups()
        source=f"https://www.sec.gov/Archives/edgar/data/{folder}/{accession}.txt"
        attempts+=1
        try:
            with urlopen(Request(source,headers={"User-Agent":agent}),timeout=15) as response:
                payload=response.read(12000001)
            if len(payload)>12000000:
                skipped_large[url]={"skipped_large":True}
                row["text_skip"]="Größenlimit überschritten – nicht analysiert"
                continue
            saved[url]=analyze_submission(payload.decode("utf-8",errors="replace"),row["form"],source)
            row["text_analysis"]=saved[url]
        except HTTPError as exc:
            errors.append(f"{row['cik']}: HTTP {exc.code}")
            if exc.code in (403,429):
                break
        except Exception as exc:
            errors.append(f"{row['cik']}: {type(exc).__name__}: {exc}")
        finally:
            time.sleep(.5)
    data["text_coverage"]={"eligible":len(targets),"skipped_large":len(skipped_large),"analyzed":len(saved),"with_hints":sum(bool(x["hints"]) for x in saved.values()),"requests":attempts,"errors":errors,"exhibits":sum(x.get("exhibits",0) for x in saved.values()),"exhibits_skipped":sum(x.get("exhibits_skipped",0) for x in saved.values()),"with_exhibit_hints":sum(any(h.get("document","").startswith("EX-99") for h in x["hints"]) for x in saved.values())}
    cache.parent.mkdir(exist_ok=True)
    cache.write_text(json.dumps({**saved,**skipped_large},ensure_ascii=False),encoding="utf-8")
    path.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
    print("SEC text analysis: "+json.dumps(data["text_coverage"]))

def self_test():
    prefix="Form 8-K. "+"Company report. "*10
    assert extract(prefix+"The company entered into a contract for $20 million.")[0]["amounts"]==["$20 million"]
    assert extract(prefix+"The company may have entered into a contract.")==[]
    assert extract(prefix+"The company lowered its revenue guidance.")[0]["label"]=="Prognosesenkung"
    assert extract(prefix+"The company raised its guidance.")[0]["label"]=="Prognoseanhebung"
    assert extract(prefix+"<script>The company raised its guidance.</script>")==[]
    assert primary_document("<DOCUMENT><TYPE>EX-99\n<TEXT>other</TEXT></DOCUMENT><DOCUMENT><TYPE>8-K\n<TEXT>main</TEXT></DOCUMENT>","8-K")=="main"
    assert extract(prefix+"Ordinary report.")==[]
    try:
        extract("Access denied")
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid report accepted")
    merger = extract(prefix+"As previously disclosed, on September 6, 2026, WaFd entered into an Agreement and Plan of Merger with EverBank.")
    assert [x["label"] for x in merger]==["Fusion / Übernahme"]
    assert merger[0]["status"]=="Bereits bekannt laut Bericht"
    assert extract(prefix+"The company entered into a credit agreement.")[0]["label"]=="Finanzierung"
    assert extract(prefix+"The company was awarded a supply contract.")[0]["label"]=="Kundenauftrag"
    assert extract(prefix+"The company entered into a contract.")[0]["label"]=="Vertrag – Art unklar"
    assert extract(prefix+"The company entered into a contract.")[0]["status"]=="Neuheit ungeklärt"
    main_doc = "<DOCUMENT><TYPE>8-K\n<TEXT>"+prefix+"</TEXT></DOCUMENT>"
    exhibit = "<DOCUMENT><TYPE>EX-99.1\n<FILENAME>release.htm\n<TEXT>"+("Company press release. "*10)+"The company raised its guidance.</TEXT></DOCUMENT>"
    result = analyze_submission(main_doc+exhibit,"8-K","source")
    assert result["exhibits"] == 1
    assert result["hints"][0]["label"] == "Prognoseanhebung"
    assert result["hints"][0]["document"] == "EX-99.1 · release.htm"
    assert analyze_submission(main_doc+exhibit.replace("EX-99.1","EX-101"),"8-K","source")["exhibits"] == 0
    assert analyze_submission(main_doc+exhibit.replace("release.htm","release.pdf"),"8-K","source")["exhibits_skipped"] == 1
    assert analyze_submission(main_doc+exhibit+exhibit,"8-K","source")["exhibits"] == 1
    assert analyze_submission(main_doc,"8-K","source")["exhibits"] == 0
    for phrase,label in [
        ("The company terminated its supply agreement.","Vertragsbeendigung"),
        ("Revenue increased by 15%.","Umsatzwachstum"),
        ("Net income grew 12 percent.","Gewinnwachstum"),
        ("The board authorized a new share repurchase program.","Aktienrückkauf"),
        ("The company completed a public offering of common stock.","Kapitalerhöhung"),
    ]:
        hint=extract(prefix+phrase)[0]
        assert hint["label"]==label and hint["summary"]==DESCRIPTIONS[label]
    assert extract(prefix+"Revenue may increase by 15%.")==[]
    assert extract(prefix+"The company did not terminate its supply agreement.")==[]
    assert metrics_for("Umsatzwachstum","Revenue increased by 15%","")==[{"name":"Wachstumsrate","value":"15%"}]
    assert metrics_for("Gewinnwachstum","Net income grew 12 percent","")[0]["value"]=="12 percent"
    assert metrics_for("Kundenauftrag","signed a supply contract"," worth $125 million over 3 years.")==[{"name":"Vertragswert","value":"$125 million"},{"name":"Vertragslaufzeit","value":"3 years"}]
    assert metrics_for("Kundenauftrag",""," for up to $20 million.")==[]
    assert metrics_for("Kundenauftrag",""," for $20 million and $5 million.")==[]
    assert metrics_for("Kundenauftrag",""," . Revenue was $20 million.")==[]
    assert metrics_for("Kundenauftrag",""," for $20 million per year.")==[]
    assert metrics_for("Finanzierung",""," for USD 12.5 million. Other news.")[0]["value"]=="USD 12.5 million"
    assert metrics_for("Vertrag – Art unklar",""," for $20 million.")==[]
    assert metrics_for("Aktienrückkauf",""," of $50 million.")[0]["name"]=="Rückkaufvolumen"
    assert metrics_for("Kapitalerhöhung",""," for $10 million.")[0]["name"]=="Platzierungsvolumen"
    assert extract(prefix+"The company was awarded a supply contract worth $125 million over 3 years.")[0]["metrics"][0]["value"]=="$125 million"
    print("SEC text self-test: 40 checks passed")
if __name__=="__main__":
    self_test() if "--self-test" in sys.argv else main()
