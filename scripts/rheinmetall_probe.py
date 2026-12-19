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
    def handle_starttag(self,tag,attrs):
        if tag=="tr":
            self.rows+=1
        if tag=="table":
            self.tables+=1
            self.table_depth+=1
        if self.table_depth:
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
        if self.cell is not None:
            self.cell[1].append(data)

    def handle_endtag(self,tag):
        if tag in ("td","th") and self.cell is not None:
            kind,parts=self.cell
            value=" ".join(" ".join(parts).split())
            if kind=="th":
                allowed=set("date datum name person position art type transaction transaktion preis price volumen volume stückzahl anzahl isin instrument financial finanzinstrument meldung details publication veröffentlichung geschäft währung currency ort place".split())
                self.headers.append(" ".join(w if w in allowed else "[word]" for w in re.findall(r"\w+",value.casefold())))
            shape=re.sub(r"[A-Za-zÄÖÜäöüß]+","W",re.sub(r"\d+","D",value))[:80]
            self.cell_shapes[shape]=self.cell_shapes.get(shape,0)+1
            self.cell=None
        if tag=="table":
            self.table_depth=max(0,self.table_depth-1)

def inspect(html):
    p=Index()
    p.feed(html)
    return {"tables":p.tables,"rows":p.rows,"table_cells":p.table_cells,"headers":p.headers[:30],"cell_shapes":dict(sorted(p.cell_shapes.items(),key=lambda x:-x[1])[:30]),"table_attributes":p.table_attributes,"table_link_shapes":dict(list(p.table_link_shapes.items())[:30]),"detail_links":len(p.links),"unique_detail_links":len(set(p.links)),"unique_detail_ids":len({x.rsplit("/",1)[1] for x in p.links}),"assessment":"index_structure_only"}

def main():
    with urlopen(Request(URL,headers={"User-Agent":"PortfolioRadar public-source feasibility probe","Accept":"text/html"}),timeout=30) as response:
        if urlsplit(response.geturl()).hostname!="www.rheinmetall.com" or response.headers.get_content_type()!="text/html":
            raise ValueError("unexpected source")
        raw=response.read(LIMIT+1)
        if len(raw)>LIMIT:
            raise ValueError("response exceeds limit")
        result=inspect(raw.decode(response.headers.get_content_charset() or "utf-8",errors="replace"))
        print("Rheinmetall MAR probe: "+json.dumps(dict(result,http_status=response.status,bytes=len(raw))))
        if not result["table_cells"] and not result["unique_detail_links"]:
            raise SystemExit("No table cells or supported detail links discovered")

if __name__=="__main__":
    main()
