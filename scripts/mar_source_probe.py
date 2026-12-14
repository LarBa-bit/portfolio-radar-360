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
            result["http_status"]=response.status
            result["bytes"]=len(raw)
    except Exception as exc:
        result={"status":"unavailable","error":str(exc)}
    print("MAR source probe: "+json.dumps({"source_url":URL,**result}))

if __name__=="__main__":
    main()
