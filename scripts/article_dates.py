"""Offline extraction of publisher-declared article dates; no network access."""
import json
import re
from datetime import date, datetime, timezone, timedelta
from html.parser import HTMLParser

ARTICLE_TYPES={"Article","NewsArticle","BlogPosting","ReportageNewsArticle","AnalysisNewsArticle"}

class Metadata(HTMLParser):
    def __init__(self):
        super().__init__()
        self.values={"published":[],"modified":[]}
        self.script=False
        self.parts=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="meta":
            key=a.get("property","").lower()
            if key in ("article:published_time","article:modified_time"):
                self.values["published" if key.endswith("published_time") else "modified"].append(a.get("content"))
        if tag=="script" and a.get("type","").lower()=="application/ld+json":
            self.script=True
            self.parts=[]
    def handle_data(self,data):
        if self.script: self.parts.append(data)
    def handle_endtag(self,tag):
        if tag=="script" and self.script:
            self.script=False
            try: self.visit(json.loads("".join(self.parts)))
            except (ValueError,RecursionError): pass
    def visit(self,node):
        if isinstance(node,list):
            for item in node: self.visit(item)
        elif isinstance(node,dict):
            types=node.get("@type",[])
            if isinstance(types,str): types=[types]
            if isinstance(types,list) and any(isinstance(t,str) and t in ARTICLE_TYPES for t in types):
                for key,field in (("published","datePublished"),("modified","dateModified")):
                    if field in node: self.values[key].append(node[field])
            if "@graph" in node: self.visit(node["@graph"])

def extract(html,now):
    if not isinstance(html,str) or len(html)>2000000:
        return {"status":"invalid_input","published_at":None,"modified_at":None}
    parser=Metadata()
    parser.feed(html)
    def resolve(values):
        dates=set()
        for value in values:
            try:
                if not isinstance(value,str): raise ValueError()
                if re.fullmatch(r"\d{4}-\d{2}-\d{2}",value):
                    day=date.fromisoformat(value)
                    if day>now.date(): raise ValueError()
                    dates.add(day.isoformat())
                    continue
                dt=datetime.fromisoformat(value.replace("Z","+00:00"))
                if dt.utcoffset() is None or dt>now+timedelta(minutes=5): raise ValueError()
                dates.add(dt.astimezone(timezone.utc).isoformat())
            except (ValueError,OverflowError): return None,"invalid_metadata"
        if len(dates)>1: return None,"conflicting_metadata"
        return next(iter(dates),None), "found" if dates else "missing"
    pub,pstatus=resolve(parser.values["published"])
    mod,mstatus=resolve(parser.values["modified"])
    if pub and mod and (mod[:10]<pub[:10] or (len(pub)>10 and len(mod)>10 and mod<pub)):
        pub=mod=None
        pstatus=mstatus="conflicting_metadata"
    return {"status":pstatus,"published_at":pub,"modified_at":mod,"modified_status":mstatus}
