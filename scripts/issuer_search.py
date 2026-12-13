"""Bounded issuer search pilot; matches are candidates, not identity assertions."""
import re
import sqlite3
import json
import time
from gleif_search_join import normalize_name

def search(db, query, limit=20):
    limit=max(1,min(100,int(limit)))
    query=query.strip()
    code=query.upper()
    if re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]",code):
        sql="SELECT DISTINCT i.lei,i.name,i.country FROM mapping m JOIN issuers i ON i.lei=m.lei WHERE m.isin=? ORDER BY i.lei LIMIT ?"
        args=(code,limit)
    elif re.fullmatch(r"[A-Z0-9]{18}[0-9]{2}",code):
        sql="SELECT lei,name,country FROM issuers WHERE lei=? LIMIT ?"
        args=(code,limit)
    else:
        term=normalize_name(query)
        if len(term)<3:
            return []
        db.create_function("normalize_name",1,normalize_name,deterministic=True)
        sql="""SELECT lei,name,country FROM issuers WHERE lei IN (
            SELECT lei FROM issuers WHERE instr(normalize_name(name),?)>0
            UNION SELECT lei FROM issuer_aliases WHERE instr(normalized,?)>0
        ) ORDER BY CASE WHEN normalize_name(name)=? THEN 0 WHEN instr(normalize_name(name),?)=1 THEN 1 ELSE 2 END,name,lei LIMIT ?"""
        args=(term,term,term,term,limit)
    return [dict(zip(("lei","name","country"),row)) for row in db.execute(sql,args)]

def main():
    with sqlite3.connect("file:gleif_search.sqlite?mode=ro",uri=True) as db:
        for query in ("DE0007030009","HWUPKR0MPOU8FGXBT394","Rheinmetall","Apple Computer, Inc.","Deutsche Borse Commodities"):
            start=time.monotonic()
            results=search(db,query)
            print("Issuer search: "+json.dumps({"query":query,"seconds":round(time.monotonic()-start,3),"results":results}))
if __name__=="__main__":
    main()
