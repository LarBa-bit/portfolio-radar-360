"""Read-only public source feasibility probe; no persistence or alerts."""
import json
import re
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from urllib.parse import urlsplit

URL="https://www.infineon.com/about/investor/corporate-governance/managers-transactions"
LIMIT=8*1024*1024

class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts=[]
        self.hidden=0
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style"):
            self.hidden+=1
    def handle_endtag(self,tag):
        if tag in ("script","style"):
            self.hidden=max(0,self.hidden-1)
    def handle_data(self,data):
        if not self.hidden:
            self.parts.append(data)

def inspect(html):
    p=VisibleText()
    p.feed(html)
    text=" ".join(" ".join(p.parts).split())
    labels=("Date of the transaction","Surname, name","Type of transaction","Volume of transaction","Date of publication")
    counts={label:len(re.findall(re.escape(label),text,re.I)) for label in labels}
    isin_count=text.count("DE0006231004")
    return {"label_counts":counts,"isin_mentions":isin_count,"status":"fields_visible" if all(counts.values()) and isin_count else "fields_missing","coverage":"unverified"}

class StructureProbe(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack=[]
        self.samples=[]
        self.counts={}
    def handle_starttag(self,tag,attrs):
        if tag not in ("area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"):
            self.stack.append((tag,dict(attrs).get("class","")[:160]))
    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0]==tag:
                del self.stack[i:]
                break
    def handle_data(self,data):
        if any(t in ("script","style") for t,c in self.stack):
            return
        label=" ".join(data.split())
        for key in ("Date of the transaction","Surname, name","Type of transaction","Volume of transaction","Date of publication"):
            if key.casefold() in label.casefold():
                self.counts[key]=self.counts.get(key,0)+1
                if self.counts[key]<=2:
                    self.samples.append({"label":key,"ancestors":self.stack[-12:]})

def structure(html):
    p=StructureProbe()
    p.feed(html)
    return {"counts":p.counts,"samples":p.samples}

class NoticeBlocks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth=0
        self.hidden=0
        self.parts=[]
        self.blocks=[]
        self.raw_blocks=[]
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style"):
            self.hidden+=1
        if tag=="div":
            if self.depth:
                self.depth+=1
            elif "cmp-text" in dict(attrs).get("class","").split():
                self.depth=1
                self.parts=[]
        if self.depth and tag in ("p","br","li","tr","td"):
            self.parts.append("\n")
    def handle_endtag(self,tag):
        if tag in ("script","style"):
            self.hidden=max(0,self.hidden-1)
        if tag=="div" and self.depth:
            self.depth-=1
            if not self.depth:
                self.raw_blocks.append("".join(self.parts))
                self.blocks.append(" ".join("".join(self.parts).split()))
    def handle_data(self,data):
        if self.depth and not self.hidden:
            self.parts.append(data)

def extract_blocks(html):
    p=NoticeBlocks()
    p.feed(html)
    labels=("Date of the transaction","Surname, name","Type of transaction","Date of publication")
    candidates=[b for b in p.blocks if any(k.casefold() in b.casefold() for k in labels)]
    single=[b for b in candidates if all(b.casefold().count(k.casefold())==1 for k in labels)]
    unique=list(dict.fromkeys(single))
    return {"candidate_blocks":len(candidates),"single_notice_candidates":len(single),"exact_text_duplicates":len(single)-len(unique),"ambiguous_blocks":len(candidates)-len(single),"unique_candidate_blocks":len(unique),"coverage":"unverified","samples":[{"characters":len(b),"isin_mentions":b.count("DE0006231004"),"volume_labels":b.casefold().count("volume of transaction")} for b in unique[:5]]}

def valid_isin(value):
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]",value):
        return False
    digits="".join(str(ord(c)-55) if c.isalpha() else c for c in value)
    return sum(sum(map(int,str(int(c)*(2 if i%2 else 1)))) for i,c in enumerate(reversed(digits)))%10==0

def publication_shape(segment):
    tail=segment.split("Date of publication",1)[-1][:100]
    # Log format only, not the original text or personal details.
    return re.sub(r"[A-Za-z]+","W",re.sub(r"\d","D",tail))[:100]

def publication_diagnostic(segment):
    tail=segment.split("Date of publication",1)[-1][:100]
    # Preserve only date-like tokens and known field vocabulary.
    tokens=re.findall(r"[A-Za-z]+|\d+|[^\w\s]",tail)
    allowed={"date","of","publication","time","utc","cet","cest","the","transaction","correction","original","notification","on","website","issuer","first","last","place","business","day","and","in","at","jan","feb","mar","apr","may","jun","jul","aug","sep","oct","nov","dec","january","february","march","april","june","july","august","september","october","november","december"}
    return " ".join(t if t.lower() in allowed or not t.isalnum() or t.isdigit() else "[word]" for t in tokens)

def normalize_candidate(segment):
    # Only extract values with explicit, unambiguous syntax.
    from datetime import date, datetime
    def read_date(label):
        prefix=re.escape(label)
        if label=="Date of publication":
            prefix+=r"(?:\s+on\s+the\s+[A-Za-z]+\s+[A-Za-z]+\s+website\s*:|\s+on\s+website\s*:)? "
            prefix=prefix.rstrip()
        m=re.search(prefix+r"\s*[:–—-]?\s*(\d{4}-\d{2}-\d{2}|\d{1,2}\.\s*\d{1,2}\.\s*\d{4})(?!\d)",segment,re.I)
        if not m:
            return None
        try:
            v=re.sub(r"\s+","",m.group(1))
            return (date.fromisoformat(v) if "-" in v else datetime.strptime(v,"%d.%m.%Y").date()).isoformat()
        except ValueError:
            return None
    isins=sorted(set(re.findall(r"\b[A-Z]{2}[A-Z0-9]{9}[0-9]\b",segment)))
    return {"transaction_date":read_date("Date of the transaction"),"publication_date":read_date("Date of publication"),"isin":isins[0] if len(isins)==1 and valid_isin(isins[0]) else None,"isin_candidates":isins,"raw_segment":segment,"boundary_status":"provisional"}

def transaction_category(segment):
    # Match only an explicit type field, never words elsewhere in the notice.
    m=re.search(r"Type of transaction\s*:\s*(.*?)\s*(?=Date of publication|Volume of transaction|Price of transaction|Price\s*\([^)]{1,20}\)\s*:|Place of transaction|$)",segment,re.I)
    if not m:
        return "unknown"
    value=" ".join(m.group(1).casefold().split()).strip(" .;")
    categories={"purchase":"purchase","buy":"purchase","sale":"sale","sell":"sale","acquisition":"acquisition_unspecified","disposal":"disposal_unspecified","gift":"gift_or_transfer","transfer":"gift_or_transfer","exercise of options":"option_exercise","grant of shares":"equity_compensation","sale to cover taxes":"tax_related"}
    if re.fullmatch(r"sale of shares as .{1,100} to cover tax(?:es)?(?: and [a-z -]{1,40})?",value):
        return "tax_related"
    if re.fullmatch(r"purchase of shares [a-z ]{1,25}exercise of stock options",value):
        return "option_exercise"
    if re.fullmatch(r"transfer of shares as .{1,100}(?:share plan|stock option plan|stock award plan)",value):
        return "plan_transfer"
    if re.fullmatch(r"transfer of shares as .{1,100}",value):
        return "share_transfer_unspecified"
    if re.fullmatch(r"sale of the shares .{1,120} to cover tax(?:es)?(?: and [a-z -]{1,40})?",value):
        return "tax_related"
    return categories.get(value,"unknown")

def category_summary(rows):
    counts={}
    for r in rows:
        group="infineon_share" if r["isin"]=="DE0006231004" else "other_or_unresolved"
        category=transaction_category(r["raw_segment"])
        bucket=counts.setdefault(group,{})
        bucket[category]=bucket.get(category,0)+1
    return counts

def type_diagnostics(rows):
    # Bounded vocabulary-only context, without names or numeric values.
    allowed=set("type of transaction purchase buy sale sell acquisition disposal gift transfer exercise options grant shares stock share award compensation tax taxes cover subscription redemption conversion exchange bond bonds debt instrument financial price volume date publication place trading venue market outside under plan allocation acceptance delivery free charge vesting settlement aggregate aggregated currency total amount number units related to the a an in on at for and or with without as from by".split())
    counts={}
    for row in rows:
        m=re.search(r"Type of transaction(.{0,180})",row["raw_segment"],re.I)
        if not m:
            key="[missing label]"
        else:
            tokens=re.findall(r"[A-Za-z]+|\d+|[^\w\s]",m.group(1))
            key=" ".join(t.lower() if t.lower() in allowed else "[number]" if t.isdigit() else t if t in ":;,.()-/" else "[word]" for t in tokens)
        counts[key]=counts.get(key,0)+1
    return {"distinct_shapes":len(counts),"examples":[{"shape":k,"count":v} for k,v in sorted(counts.items(),key=lambda x:(-x[1],x[0]))[:20]]}

def volume_number(token):
    from decimal import Decimal
    # Preserve established English convention; only accept German when both separators disambiguate.
    if re.fullmatch(r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?",token):
        return Decimal(token.replace(",",""))
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+,\d+",token):
        return Decimal(token.replace(".","").replace(",","."))
    return None

def financial_fields(segment):
    from decimal import Decimal
    # English numeric notation only; do not infer missing currency or aggregate rows.
    number=r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
    patterns={"price":r"\bPrice\s*\(\s*(EUR|EURO|€|USD|US\$|GBP|CHF|JPY|AUD|CAD|HKD|CNY)\s*\)\s*:\s*("+number+r")(?=\s+(?!\s*\d)|$)",
              "units":r"\b(?:No\.|Number)\s+of units\s*:\s*("+number+r")(?=\s+(?!\s*\d)|$)",
              "volume":r"\bVolume of transaction\s*:\s*(\d[\d.,]*)(?=\s+(?!\s*\d)|$)"}
    matches={k:list(re.finditer(p,segment,re.I)) for k,p in patterns.items()}
    suffix=list(re.finditer(r"\bPrice\s*\(\s*each\s*\)\s*:\s*("+number+r")\s+(EUR|EURO|USD|GBP|CHF|JPY|AUD|CAD|HKD|CNY|€)(?=\s|$)",segment,re.I))
    price_values=[(m.group(2),m.group(1)) for m in matches["price"]]+[(m.group(1),m.group(2)) for m in suffix]
    label_counts={ "price":len(re.findall(r"\bPrice\s*\([^)]{1,40}\)\s*:",segment,re.I)), "units":len(re.findall(r"\b(?:No\.|Number)\s+of units\s*:",segment,re.I)), "volume":len(re.findall(r"\bVolume of transaction\s*:",segment,re.I))}
    result={k:None for k in patterns}
    result["currency"]=None
    for k,ms in matches.items():
        if k!="price" and len(ms)==1 and label_counts[k]==1:
            result[k]=volume_number(ms[0].group(1)) if k=="volume" else Decimal(ms[0].group(1).replace(",",""))
    if len(price_values)==1 and label_counts["price"]==1:
        amount,currency=price_values[0]
        result["price"]=Decimal(amount.replace(",",""))
        currency=currency.upper()
        result["currency"]={"EURO":"EUR","€":"EUR","US$":"USD"}.get(currency,currency)
    result["multiple_fields"]=[k for k,n in label_counts.items() if n>1]
    result["arithmetic_status"]="not_comparable"
    if not result["multiple_fields"] and all(result[k] is not None for k in patterns):
        result["arithmetic_status"]="numeric_match" if abs(result["price"]*result["units"]-result["volume"])<=Decimal("0.01") else "numeric_difference"
    return result

def price_label_summary(rows):
    counts={}
    for r in rows:
        labels=re.findall(r"\bPrice\s*\(([^)]{1,20})\)\s*:",r["raw_segment"],re.I)
        for label in labels:
            value=label.strip().upper()
            key=value if value in {"EACH","EUR","EURO","€","USD","US$","GBP","CHF","JPY","AUD","CAD","HKD","CNY"} else "[other]"
            counts[key]=counts.get(key,0)+1
    return counts

def financial_structure(rows):
    # Only financial vocabulary and punctuation; never log amounts or personal text.
    allowed=set("price prices per unit units share shares currency eur euro usd gbp chf jpy aud cad hkd cny amount total volume of transaction no number aggregated aggregate individual in each piece nominal value percentage percent trading venue place date publication".split())
    def mask(value):
        return " ".join(t.casefold() if t.casefold() in allowed else "[number]" if t.isdigit() else t if t in "€$£¥%:;,.()-/" else "[word]" for t in re.findall(r"[A-Za-z]+|\d+|[^\w\s]",value))
    counts={}
    multiplicity={}
    for row in rows:
        segment=row["raw_segment"]
        labels=list(re.finditer(r"\b(?:Price\s*\([^)]{1,40}\)\s*:|(?:No\.|Number)\s+of units\s*:|Volume of transaction\s*:)",segment,re.I))
        sequence=" | ".join(mask(m.group()) for m in labels)
        multiplicity[sequence]=multiplicity.get(sequence,0)+1
        for m in labels:
            if m.group().casefold().startswith("price"):
                key=mask(segment[m.start():min(m.end()+45,len(segment))])
                counts[key]=counts.get(key,0)+1
    def top(d):
        return [{"shape":k,"count":v} for k,v in sorted(d.items(),key=lambda x:(-x[1],x[0]))[:25]]
    return {"price_shapes":top(counts),"field_sequences":top(multiplicity),"distinct_price_shapes":len(counts)}

def financial_groups(segment):
    starts=list(re.finditer(r"\bPrice\s*\([^)]{1,40}\)\s*:",segment,re.I))
    groups=[]
    for i,m in enumerate(starts):
        end=starts[i+1].start() if i+1<len(starts) else len(segment)
        part=segment[m.start():end]
        fields=financial_fields(part)
        fields["aggregate_marker"]=bool(re.search(r"\baggregated?\s+(?:No\.|Number)\s+of units",part,re.I))
        groups.append(fields)
    return groups

def group_summary(rows):
    from decimal import Decimal
    groups=[g for r in rows for g in financial_groups(r["raw_segment"])]
    differences=[abs(g["price"]*g["units"]-g["volume"]) for g in groups if g["arithmetic_status"]=="numeric_difference"]
    return {"candidate_groups":len(groups),"aggregate_marked":sum(g["aggregate_marker"] for g in groups),"complete":sum(all(g[k] is not None for k in ("price","units","volume","currency")) for g in groups),"arithmetic":{k:sum(g["arithmetic_status"]==k for g in groups) for k in ("numeric_match","numeric_difference","not_comparable")},"difference_bands":{"up_to_one":sum(d<=Decimal("1") for d in differences),"one_to_hundred":sum(Decimal("1")<d<=Decimal("100") for d in differences),"above_hundred":sum(d>Decimal("100") for d in differences)},"assessment":"candidate_groups_only_no_summing"}

def reconciliation(segment):
    from decimal import Decimal
    groups=financial_groups(segment)
    starts=list(re.finditer(r"\bPrice\s*\([^)]{1,40}\)\s*:",segment,re.I))
    for i,g in enumerate(groups):
        part=segment[starts[i].start():starts[i+1].start() if i+1<len(starts) else len(segment)]
        m=re.search(r"\bVolume of transaction\s*:\s*(\d[\d.,]*)\s+(EURO|EUR|USD|GBP|CHF|JPY|AUD|CAD|HKD|CNY|€)(?![A-Za-z])",part,re.I)
        g["volume_currency"]={"EURO":"EUR","€":"EUR"}.get(m.group(2).upper(),m.group(2).upper()) if m and g["volume"] is not None and volume_number(m.group(1))==g["volume"] else None
    rounding={"within_display_precision":0,"outside_display_precision":0}
    for g in groups:
        if g["arithmetic_status"]=="numeric_difference" and g["currency"]==g["volume_currency"]:
            tolerance=(Decimal(10)**g["price"].as_tuple().exponent)*g["units"]/2+(Decimal(10)**g["volume"].as_tuple().exponent)/2
            delta=abs(g["price"]*g["units"]-g["volume"])
            rounding["within_display_precision" if delta<=tolerance else "outside_display_precision"]+=1
    marked=[g for g in groups if g["aggregate_marker"]]
    detail=[g for g in groups if not g["aggregate_marker"]]
    status="not_applicable"
    if len(groups)>1:
        status="ambiguous_structure"
        if len(marked)==1 and groups[-1]["aggregate_marker"] and detail:
            status="incomplete_or_currency_unverified"
            if all(g["units"] is not None and g["volume"] is not None and g["currency"] and g["currency"]==g["volume_currency"]==marked[0]["currency"] for g in groups):
                status="numeric_match" if sum(g["units"] for g in detail)==marked[0]["units"] and abs(sum(g["volume"] for g in detail)-marked[0]["volume"])<=Decimal("0.01") else "numeric_difference"
    return {"aggregate_status":status,"volume_currency_explicit":sum(g["volume_currency"] is not None for g in groups),"currency_conflicts":sum(bool(g["currency"] and g["volume_currency"] and g["currency"]!=g["volume_currency"]) for g in groups),"rounding":rounding,"missing":{k:sum(g[k] is None for g in groups) for k in ("price","units","volume","currency","volume_currency")}}

def reconciliation_summary(rows):
    results=[reconciliation(r["raw_segment"]) for r in rows]
    statuses={}
    for r in results:
        k=r["aggregate_status"]
        statuses[k]=statuses.get(k,0)+1
    return {"aggregate_status":statuses,"volume_currency_explicit":sum(r["volume_currency_explicit"] for r in results),"currency_conflicts":sum(r["currency_conflicts"] for r in results),"rounding":{k:sum(r["rounding"][k] for r in results) for k in ("within_display_precision","outside_display_precision")},"missing":{k:sum(r["missing"][k] for r in results) for k in ("price","units","volume","currency","volume_currency")},"assessment":"provisional_reconciliation_no_persistence"}

def volume_interpretation(part, fields):
    from decimal import Decimal
    if fields["volume"] is not None:
        return "not_needed"
    if fields["multiple_fields"] or fields["price"] is None or fields["units"] is None:
        return "insufficient_context"
    m=re.search(r"\bVolume of transaction\s*:\s*(\d{1,3}(?:,\d{3})+,\d{2})\s+(EURO|EUR|USD|GBP|CHF|JPY|AUD|CAD|HKD|CNY|€)(?![A-Za-z0-9])",part,re.I)
    if not m:
        return "unsupported_format"
    currency={"EURO":"EUR","€":"EUR"}.get(m.group(2).upper(),m.group(2).upper())
    if currency!=fields["currency"]:
        return "currency_unverified"
    integer,fraction=m.group(1).rsplit(",",1)
    candidate=Decimal(integer.replace(",","")+"."+fraction)
    delta=abs(fields["price"]*fields["units"]-candidate)
    tolerance=Decimal(10)**fields["price"].as_tuple().exponent*fields["units"]/2+Decimal("0.005")
    if delta<=Decimal("0.01"):
        return "candidate_numeric_match"
    if delta<=tolerance:
        return "candidate_within_display_precision"
    return "candidate_outside_display_precision"

def exception_diagnostics(rows):
    # Publish only bounded field shapes and boolean comparisons, not source values.
    allowed=set("volume of transaction euro eur usd gbp chf jpy aud cad hkd cny not applicable available unknown none nil zero aggregated no number units price each date publication place trading venue n a".split())
    def mask(s):
        return " ".join(t.casefold() if t.casefold() in allowed else "[number]" if t.isdigit() else t if t in "€$£¥:;,.()-/" else "[word]" for t in re.findall(r"[A-Za-z]+|\d+|[^\w\s]",s))
    missing={}
    digit_shapes={}
    interpretations={}
    aggregate=[]
    for row in rows:
        segment=row["raw_segment"]
        groups=financial_groups(segment)
        starts=list(re.finditer(r"\bPrice\s*\([^)]{1,40}\)\s*:",segment,re.I))
        for i,g in enumerate(groups):
            if g["volume"] is None:
                part=segment[starts[i].start():starts[i+1].start() if i+1<len(starts) else len(segment)]
                m=re.search(r"Volume of transaction\s*:",part,re.I)
                key=mask(part[m.start():m.end()+45]) if m else "[missing label]"
                missing[key]=missing.get(key,0)+1
                token=re.match(r"\s*(\d[\d.,]{0,79})(?![\d.,])",part[m.end():]) if m else None
                shape=re.sub(r"\d+",lambda x:"D"+str(len(x.group())),token.group(1)) if token else "[no bounded numeric token]"
                digit_shapes[shape]=digit_shapes.get(shape,0)+1
                status=volume_interpretation(part,g)
                interpretations[status]=interpretations.get(status,0)+1
        if reconciliation(segment)["aggregate_status"]=="numeric_difference":
            marked=[g for g in groups if g["aggregate_marker"]][0]
            detail=[g for g in groups if not g["aggregate_marker"]]
            aggregate.append({"units_match":sum(g["units"] for g in detail)==marked["units"],"volume_match":abs(sum(g["volume"] for g in detail)-marked["volume"])<=__import__("decimal").Decimal("0.01"),"detail_count":len(detail)})
    return {"missing_volume_shapes":missing,"missing_volume_digit_shapes":digit_shapes,"volume_interpretations":interpretations,"aggregate_differences":aggregate[:20],"assessment":"diagnostic_only"}

def financial_summary(rows):
    fields=[financial_fields(r["raw_segment"]) for r in rows]
    return {"price_labels":price_label_summary(rows),"structure":financial_structure(rows),"groups":group_summary(rows),"reconciliation":reconciliation_summary(rows),"exceptions":exception_diagnostics(rows),**{k:sum(r[k] is not None for r in fields) for k in ("price","units","volume","currency")},"multiple_fields":sum(bool(r["multiple_fields"]) for r in fields),"arithmetic":{k:sum(r["arithmetic_status"]==k for r in fields) for k in ("numeric_match","numeric_difference","not_comparable")},"assessment":"numeric_only_currency_of_volume_unverified"}

def normalization_summary(segments):
    rows=[normalize_candidate(s) for s in segments]
    return {"segments":len(rows),"transaction_categories":category_summary(rows),"type_diagnostics":type_diagnostics(rows),"unknown_type_diagnostics":type_diagnostics([r for r in rows if transaction_category(r["raw_segment"])=="unknown"]),"financial_fields":financial_summary(rows),"transaction_dates":sum(r["transaction_date"] is not None for r in rows),"publication_dates":sum(r["publication_date"] is not None for r in rows),"single_isin":sum(r["isin"] is not None for r in rows),"infineon_isin":sum(r["isin"]=="DE0006231004" for r in rows),"paired_dates":sum(bool(r["transaction_date"] and r["publication_date"]) for r in rows),"missing_date_pairs":sum(not (r["transaction_date"] and r["publication_date"]) for r in rows),"date_order_conflicts":sum(bool(r["transaction_date"] and r["publication_date"] and r["transaction_date"]>r["publication_date"]) for r in rows),"assessment":"provisional_only","invalid_isin_candidates":sorted({v for r in rows for v in r["isin_candidates"] if not valid_isin(v)}),"other_valid_isins":{v:sum(r["isin"]==v for r in rows) for v in sorted({r["isin"] for r in rows if r["isin"] and r["isin"]!="DE0006231004"})},"unparsed_publication_examples":list(dict.fromkeys(publication_diagnostic(r["raw_segment"]) for r in rows if not r["publication_date"]))[:5],"unparsed_publication_shapes":sorted({publication_shape(r["raw_segment"]) for r in rows if not r["publication_date"]})[:12]}

def markup_boundary_diagnostics(html):
    p=NoticeBlocks()
    p.feed(html)
    counts={}
    for raw in p.raw_blocks:
        starts=list(re.finditer(r"Date\s+of\s+the\s+transaction",raw,re.I))
        for i in range(1,len(starts)):
            edge=raw[starts[i-1].end():starts[i].start()]
            publications=list(re.finditer(r"Date\s+of\s+publication",edge,re.I))
            if not publications:
                key="publication_label_missing"
            else:
                tail=edge[publications[-1].end():]
                date=re.search(r"\d{4}-\d{2}-\d{2,3}|\d{1,2}\.\s*\d{1,2}\.\s*\d{4}",tail)
                if not date:
                    key="publication_date_shape_missing"
                else:
                    rest=tail[date.end():]
                    key="extra_text_after_date" if rest.strip() else "whitespace_after_date"
                    key+="|line_breaks="+str(min(rest.count("\n"),20))
            counts[key]=counts.get(key,0)+1
    return {"edge_counts":counts,"assessment":"line_break_markers_from_html_not_verified_notice_boundaries"}

def boundary_diagnostics(blocks):
    # Inspect normalized text edges without exposing names, dates or amounts.
    allowed=set("date of the transaction publication on website surname name type price volume units place trading venue isin financial instrument identification code position reason notification initial amendment correction managers transactions".split())
    def mask(value):
        return " ".join(t.casefold() if t.casefold() in allowed else "[number]" if t.isdigit() else t if t in ":;,.()-/" else "[word]" for t in re.findall(r"[A-Za-z]+|\d+|[^\w\s]",value))
    prefixes={}
    internal={}
    tails={}
    def add(target,key):
        target[key]=target.get(key,0)+1
    for block in blocks:
        starts=list(re.finditer(r"Date of the transaction",block,re.I))
        if not starts:
            continue
        add(prefixes,mask(block[max(0,starts[0].start()-100):starts[0].start()]) or "[empty]")
        for m in starts[1:]:
            add(internal,mask(block[max(0,m.start()-100):m.start()]) or "[empty]")
        add(tails,mask(block[-100:]) or "[empty]")
    def top(d):
        return [{"shape":k,"count":v} for k,v in sorted(d.items(),key=lambda x:(-x[1],x[0]))[:25]]
    return {"container_prefixes":top(prefixes),"internal_edges":top(internal),"container_tails":top(tails),"internal_edge_count":sum(internal.values()),"assessment":"normalized_text_edges_only"}

def prepare_notice_candidates(segments):
    import hashlib
    records=[]
    for segment in dict.fromkeys(segments):
        row=normalize_candidate(segment)
        publications=list(re.finditer(r"\bDate of publication\b[^:]{0,100}:\s*(\d{4}-\d{2}-\d{2}|\d{1,2}\.\d{1,2}\.\d{4})(?![\d.-])",segment,re.I))
        extra=None
        if len(publications)==1:
            extra=segment[publications[0].end():].strip()
        reasons=[]
        if extra is None or not row["publication_date"]:
            reasons.append("publication_unverified")
        elif extra:
            reasons.append("trailing_context_unassigned")
        if not row["transaction_date"] or not row["isin"]:
            reasons.append("identity_fields_incomplete")
        records.append({"candidate_id":"MAR:infineon:"+hashlib.sha256(segment.encode("utf-8")).hexdigest(),"raw_segment":segment,"isin":row["isin"],"transaction_date":row["transaction_date"],"publication_date":row["publication_date"],"category":transaction_category(segment),"financial_groups":json.loads(json.dumps(financial_groups(segment),default=str)),"trailing_context":extra,"review_reasons":reasons,"status":"review_required" if reasons else "structured_candidate","boundary_status":"provisional"})
    return records

def preparation_summary(segments):
    records=prepare_notice_candidates(segments)
    counts={}
    for row in records:
        for reason in row["review_reasons"]:
            counts[reason]=counts.get(reason,0)+1
    return {"candidates":len(records),"structured_candidates":sum(r["status"]=="structured_candidate" for r in records),"review_required":sum(r["status"]=="review_required" for r in records),"review_reasons":counts,"unique_candidate_ids":len({r["candidate_id"] for r in records}),"assessment":"content_fingerprint_only_no_persistence"}

def storage_replay(records):
    import sqlite3
    from contextlib import closing
    from datetime import datetime, timezone
    from mar_store import ingest
    now=datetime.now(timezone.utc).isoformat()
    with closing(sqlite3.connect(":memory:")) as db:
        first=ingest(db,records,now)
        second=ingest(db,records,now)
        stored=[json.loads(r[0]) for r in db.execute("SELECT payload FROM mar_candidates")]
        expected={r["candidate_id"]:r for r in records}
        actual={r["candidate_id"]:r for r in stored}
        if first["historical"]!=len(records) or second!={"historical":0,"newly_observed":0,"known":len(records),"changed_metadata":0} or actual!=expected:
            raise RuntimeError("MAR storage replay mismatch")
        from mar_review import review
        from datetime import date
        analysis=review(stored,date.fromisoformat(now[:10]))
        return {"review":analysis,"first":first,"replay":second,"stored":len(stored),"review_required":sum(r["status"]=="review_required" for r in stored),"payloads_preserved":True,"assessment":"temporary_memory_only"}

def split_diagnostics(html, replay=False):
    p=NoticeBlocks()
    p.feed(html)
    labels=("Date of the transaction","Surname, name","Type of transaction","Date of publication")
    pattern=re.compile("|".join(map(re.escape,labels)),re.I)
    sequences={}
    candidates=[]
    rejected=0
    for b in p.blocks:
        matches=list(pattern.finditer(b))
        if not matches:
            continue
        order=[m.group().casefold() for m in matches]
        signature=" | ".join(order[:4])
        sequences[signature]=sequences.get(signature,0)+1
        # Only accept a repeated four-label cycle; do not infer missing fields.
        if len(order)%4 or set(order[:4])!={k.casefold() for k in labels} or order!=order[:4]*(len(order)//4):
            rejected+=1
            continue
        for i in range(0,len(matches),4):
            start=matches[i].start()
            end=matches[i+4].start() if i+4<len(matches) else len(b)
            candidates.append(b[start:end].strip())
    unique=list(dict.fromkeys(candidates))
    report={"first_label_sequences":sequences,"boundary_diagnostics":boundary_diagnostics(p.blocks),"markup_boundary_diagnostics":markup_boundary_diagnostics(html),"cycle_candidates":len(candidates),"exact_segment_duplicates":len(candidates)-len(unique),"unique_segments":len(unique),"rejected_containers":rejected,"coverage":"unverified","boundary_status":"provisional","preparation":preparation_summary(unique),"normalization":normalization_summary(unique),"samples":[{"characters":len(b),"isin_mentions":b.count("DE0006231004"),"volume_labels":b.casefold().count("volume of transaction")} for b in unique[:5]]}

    if replay:
        report["storage_replay"]=storage_replay(prepare_notice_candidates(unique))
    return report

def main():
    try:
        with urlopen(Request(URL,headers={"User-Agent":"PortfolioRadar public-source feasibility probe","Accept":"text/html"}),timeout=30) as response:
            if urlsplit(response.geturl()).hostname not in ("www.infineon.com","infineon.com"):
                raise ValueError("unexpected redirect host")
            if response.headers.get_content_type()!="text/html":
                raise ValueError("unexpected content type")
            raw=response.read(LIMIT+1)
            if len(raw)>LIMIT:
                raise ValueError("response exceeds limit")
            html=raw.decode(response.headers.get_content_charset() or "utf-8",errors="replace")
            result=inspect(html)
            print("MAR structure: "+json.dumps(structure(html)))
            print("MAR blocks: "+json.dumps(extract_blocks(html)))
            report=split_diagnostics(html,replay=True)
            print("MAR split: "+json.dumps(report))
            from insider_panel import panel
            from datetime import datetime, timezone
            from pathlib import Path
            analysis=report.get("storage_replay",{}).get("review")
            payload=panel("DE0006231004",datetime.now(timezone.utc).date().isoformat(),analysis)
            Path("insider-panel-mar.json").write_text(json.dumps(payload,indent=2),encoding="utf-8")
            print("Insider panel MAR: "+json.dumps(payload))
            result["http_status"]=response.status
            result["bytes"]=len(raw)
    except Exception as exc:
        result={"status":"unavailable","error":str(exc)}
    print("MAR source probe: "+json.dumps({"source_url":URL,**result}))
    if result.get("status")=="unavailable":
        raise SystemExit(1)

if __name__=="__main__":
    main()
