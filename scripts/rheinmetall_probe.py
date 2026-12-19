"""Read-only source feasibility probe; no personal values in logs."""
import json
import re
from html.parser import HTMLParser
from urllib.parse import urljoin,urlsplit
from urllib.request import Request,urlopen

URL="https://www.rheinmetall.com/de/investor-relations/veroeffentlichungen/managers-transactions"
LIMIT=8*1024*1024

class Index(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links=[]
        self.rows=0
        self.tables=0
        self.table_depth=0
        self.table_link_shapes={}
        self.table_cells=0
        self.cell=None
        self.cell_shapes={}
        self.table_attributes={}
        self.headers=[]
        self.current_row=None
        self.data_rows=[]
        self.header_rows=[]
        self.row_tags={}
        self.detail_path_mentions=0
        self.scripts=set()
        self.row_classes={}
        self.pagination_markers={}
        self.icon_classes={}
        self.inline_script=None
        self.inline_scripts=[]
    def handle_starttag(self,tag,attrs):
        attributes=dict(attrs)
        if tag=="script" and not attributes.get("src"):
            self.inline_script=[]
        if tag=="script" and attributes.get("src"):
            u=urlsplit(urljoin(URL,attributes["src"]))
            if u.scheme=="https" and u.hostname=="www.rheinmetall.com":
                self.scripts.add(u.path)
        classes=(attributes.get("class") or "").split()
        for token in classes:
            if re.search(r"paginat|load.more|next.page|page.size",token,re.I):
                self.pagination_markers[token]=self.pagination_markers.get(token,0)+1
        if self.table_depth and tag in ("tr","i"):
            target=self.row_classes if tag=="tr" else self.icon_classes
            for token in classes:
                target[token]=target.get(token,0)+1
        if tag=="tr":
            self.rows+=1
            if self.table_depth:
                self.current_row=[]
        if tag=="table":
            self.tables+=1
            self.table_depth+=1
        if self.table_depth:
            if self.current_row is not None:
                self.row_tags[tag]=self.row_tags.get(tag,0)+1
            for key,value in attrs:
                if key.startswith("data-") or key in ("onclick","role"):
                    label=tag+":"+key
                    self.table_attributes[label]=self.table_attributes.get(label,0)+1
        if tag in ("td","th") and self.table_depth:
            self.table_cells+=1
            self.cell=(tag,[])
        if tag=="a":
            href=dict(attrs).get("href") or ""
            u=urlsplit(urljoin(URL,href))
            if self.table_depth:
                shape=re.sub(r"\d+","[number]",u.path) if u.hostname=="www.rheinmetall.com" else "[external]"
                shape=shape[:180]
                self.table_link_shapes[shape]=self.table_link_shapes.get(shape,0)+1
            if u.scheme=="https" and u.hostname=="www.rheinmetall.com" and not u.username and not u.password and u.port is None and re.fullmatch(r"/de/ir-data/[^/]+/\d+/?",u.path):
                self.links.append(u.path.rstrip("/"))

    def handle_data(self,data):
        if self.inline_script is not None:
            self.inline_script.append(data)
        if self.cell is not None:
            self.cell[1].append(data)

    def handle_endtag(self,tag):
        if tag=="script" and self.inline_script is not None:
            self.inline_scripts.append("".join(self.inline_script))
            self.inline_script=None
        if tag in ("td","th") and self.cell is not None:
            kind,parts=self.cell
            value=" ".join(" ".join(parts).split())
            if self.current_row is not None:
                self.current_row.append((kind,value))
            if kind=="th":
                allowed=set("date datum name person position art type transaction transaktion preis price volumen volume stückzahl anzahl isin instrument financial finanzinstrument meldung details publication veröffentlichung geschäft währung currency ort place".split())
                self.headers.append(" ".join(w if w in allowed else "[word]" for w in re.findall(r"\w+",value.casefold())))
            shape=re.sub(r"[A-Za-zÄÖÜäöüß]+","W",re.sub(r"\d+","D",value))[:80]
            self.cell_shapes[shape]=self.cell_shapes.get(shape,0)+1
            self.cell=None
        if tag=="tr" and self.current_row is not None:
            target=self.header_rows if any(k=="th" for k,v in self.current_row) else self.data_rows
            target.append([v for k,v in self.current_row])
            self.current_row=None
        if tag=="table":
            self.table_depth=max(0,self.table_depth-1)

def row_summary(rows):
    from datetime import datetime
    widths={}
    columns={}
    for row in rows:
        widths[str(len(row))]=widths.get(str(len(row)),0)+1
        for i,value in enumerate(row):
            bucket=columns.setdefault(str(i+1),{"empty":0,"valid_date":0,"other":0})
            if not value:
                bucket["empty"]+=1
                continue
            try:
                datetime.strptime(value,"%d.%m.%Y")
            except ValueError:
                bucket["other"]+=1
            else:
                bucket["valid_date"]+=1
    return {"data_rows":len(rows),"widths":widths,"columns":columns,"unique_rows":len({tuple(r) for r in rows})}

def url_candidates(payloads):
    # Nuxt can serialize strings directly or via function parameter aliases.
    pattern=re.compile(r'''(?:^|[,{])\s*(?:"url"|'url'|url)\s*:\s*("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[A-Za-z_$][\w$]*)''')
    counts={}
    paths={}
    for s in payloads:
        for m in pattern.finditer(s):
            token=m.group(1)
            if not token.startswith('"'):
                kind="single_quoted" if token.startswith("'") else "alias_or_keyword"
            else:
                try:
                    value=json.loads(token)
                    u=urlsplit(urljoin(URL,value))
                    if value and u.scheme=="https" and u.hostname=="www.rheinmetall.com" and not u.username and not u.password and u.port in (None,443):
                        kind="same_host_literal"
                        shape="/".join(part if part in ("","de","en","ir-data","investor-relations","veroeffentlichungen","managers-transactions") else "[segment]" for part in u.path.split("/"))
                        paths[shape]=paths.get(shape,0)+1
                    else:
                        kind="other_literal"
                except ValueError:
                    kind="unsupported_literal"
            counts[kind]=counts.get(kind,0)+1
    return {"value_shapes":counts,"same_host_path_shapes":paths,"assessment":"literal_candidates_only_no_requests"}

def embedded_summary(scripts):
    payloads=[s for s in scripts if re.search(r"\b(?:window\.)?__NUXT__\s*=",s)]
    terms=("isin","transactionDate","publicationDate","transactionType","price","volume","currency","quantity","managersTransactions","directorsDealings","financialInstrument","person","position","totalPages","totalCount")
    # Inspect literal property names only; never execute the serialized state.
    key_pattern=re.compile(r'''(?:^|[,{])\s*(?:"([A-Za-z_$][\w$]*)"|'([A-Za-z_$][\w$]*)'|([A-Za-z_$][\w$]*))\s*:''')
    keys={}
    for s in payloads:
        for match in key_pattern.finditer(s):
            key=next(x for x in match.groups() if x is not None)
            if re.search(r"transaction|dealing|instrument|date|publish|person|position|price|volume|currency|quantity|identifier|^id$|^uuid$|^url$|detail|page|total|^isin$",key,re.I):
                keys[key]=keys.get(key,0)+1
    counts={}
    for term in terms:
        counts[term]=sum(len(re.findall(r"(?<![\w$])"+re.escape(term)+r"(?![\w$])",s,re.I)) for s in payloads)
    return {"inline_scripts":len(scripts),"nuxt_payloads":len(payloads),"payload_chars":sum(map(len,payloads)),"field_token_mentions":counts,"url_candidates":url_candidates(payloads),"candidate_property_names":dict(sorted(keys.items(),key=lambda x:(-x[1],x[0]))[:60]),"assessment":"lexical_only_not_parsed"}

def inspect(html):
    p=Index()
    p.feed(html)
    return {"tables":p.tables,"rows":p.rows,"row_summary":row_summary(p.data_rows),"row_tags":p.row_tags,"embedded_state":embedded_summary(p.inline_scripts),"row_classes":p.row_classes,"icon_classes":p.icon_classes,"pagination_markers":p.pagination_markers,"same_host_script_paths":sorted(p.scripts)[:30],"embedded_ir_path_mentions":len(re.findall(r"/(?:de|en)/ir-data/",html,re.I)),"table_cells":p.table_cells,"headers":p.headers[:30],"cell_shapes":dict(sorted(p.cell_shapes.items(),key=lambda x:-x[1])[:30]),"table_attributes":p.table_attributes,"table_link_shapes":dict(list(p.table_link_shapes.items())[:30]),"detail_links":len(p.links),"unique_detail_links":len(set(p.links)),"unique_detail_ids":len({x.rsplit("/",1)[1] for x in p.links}),"assessment":"index_structure_only"}

def detail_urls(html):
    p=Index()
    p.feed(html)
    result=[]
    for s in p.inline_scripts:
        if not re.search(r"\b(?:window\.)?__NUXT__\s*=",s):
            continue
        for m in re.finditer(r'''(?:^|[,{])\s*(?:"url"|'url'|url)\s*:\s*("(?:\\.|[^"\\])*")''',s):
            try:
                u=urlsplit(urljoin(URL,json.loads(m.group(1))))
                if u.scheme=="https" and u.netloc=="www.rheinmetall.com" and not u.query and not u.fragment and re.fullmatch(r"/de/ir-data/[A-Za-z0-9_-]+/[A-Za-z0-9_-]+/?",u.path):
                    result.append("https://www.rheinmetall.com"+u.path)
            except ValueError:
                continue
    return list(dict.fromkeys(result))

def probe_details(html):
    from urllib.request import build_opener, HTTPRedirectHandler
    import time
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):
            return None
    urls=detail_urls(html)
    results=[]
    for url in urls[:2]:
        try:
            with build_opener(NoRedirect()).open(Request(url,headers={"User-Agent":"PortfolioRadar public-source feasibility probe","Accept":"text/html,application/json"}),timeout=15) as response:
                raw=response.read(2*1024*1024+1)
                if len(raw)>2*1024*1024:
                    raise ValueError("limit")
                content=raw.decode(response.headers.get_content_charset() or "utf-8",errors="replace")
                terms=("ISIN","Transaktionsdatum","Datum des Geschäfts","Preis","Volumen","Währung","price","volume","currency")
                results.append({"status":response.status,"content_type":response.headers.get_content_type(),"bytes":len(raw),"field_mentions":{t:len(re.findall(r"\b"+re.escape(t)+r"\b",content,re.I)) for t in terms}})
        except Exception as exc:
            results.append({"error_type":type(exc).__name__,"http_status":getattr(exc,"code",None)})
        time.sleep(0.5)
    return {"unique_candidates":len(urls),"attempted":len(results),"results":results,"assessment":"bounded_detail_feasibility_only"}

def main():
    with urlopen(Request(URL,headers={"User-Agent":"PortfolioRadar public-source feasibility probe","Accept":"text/html"}),timeout=30) as response:
        if urlsplit(response.geturl()).hostname!="www.rheinmetall.com" or response.headers.get_content_type()!="text/html":
            raise ValueError("unexpected source")
        raw=response.read(LIMIT+1)
        if len(raw)>LIMIT:
            raise ValueError("response exceeds limit")
        html=raw.decode(response.headers.get_content_charset() or "utf-8",errors="replace")
        result=inspect(html)
        result["detail_probe"]=probe_details(html)
        print("Rheinmetall MAR probe: "+json.dumps(dict(result,http_status=response.status,bytes=len(raw))))
        if not result["table_cells"] and not result["unique_detail_links"]:
            raise SystemExit("No table cells or supported detail links discovered")

if __name__=="__main__":
    main()
