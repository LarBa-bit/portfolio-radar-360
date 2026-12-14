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
            result=inspect(raw.decode(response.headers.get_content_charset() or "utf-8",errors="replace"))
            result["http_status"]=response.status
            result["bytes"]=len(raw)
    except Exception as exc:
        result={"status":"unavailable","error":str(exc)}
    print("MAR source probe: "+json.dumps({"source_url":URL,**result}))

if __name__=="__main__":
    main()
