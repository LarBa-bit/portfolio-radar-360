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
    def handle_starttag(self,tag,attrs):
        if tag=="tr":
            self.rows+=1
        if tag=="table":
            self.tables+=1
        if tag=="a":
            href=dict(attrs).get("href") or ""
            u=urlsplit(urljoin(URL,href))
            if u.scheme=="https" and u.hostname=="www.rheinmetall.com" and not u.username and not u.password and u.port is None and re.fullmatch(r"/de/ir-data/[^/]+/\d+/?",u.path):
                self.links.append(u.path.rstrip("/"))

def inspect(html):
    p=Index()
    p.feed(html)
    return {"tables":p.tables,"rows":p.rows,"detail_links":len(p.links),"unique_detail_links":len(set(p.links)),"unique_detail_ids":len({x.rsplit("/",1)[1] for x in p.links}),"assessment":"index_structure_only"}

def main():
    with urlopen(Request(URL,headers={"User-Agent":"PortfolioRadar public-source feasibility probe","Accept":"text/html"}),timeout=30) as response:
        if urlsplit(response.geturl()).hostname!="www.rheinmetall.com" or response.headers.get_content_type()!="text/html":
            raise ValueError("unexpected source")
        raw=response.read(LIMIT+1)
        if len(raw)>LIMIT:
            raise ValueError("response exceeds limit")
        result=inspect(raw.decode(response.headers.get_content_charset() or "utf-8",errors="replace"))
        print("Rheinmetall MAR probe: "+json.dumps(dict(result,http_status=response.status,bytes=len(raw))))
        if not result["unique_detail_links"]:
            raise SystemExit("No supported detail links discovered")

if __name__=="__main__":
    main()
