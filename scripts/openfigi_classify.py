"""Conservative classification of OpenFIGI mapping responses."""
def summarize(isin,item):
    rows=item.get("data") or []
    if item.get("error") or item.get("warning") or not rows:
        return {"isin":isin,"category":"unknown","status":"unresolved","listings":[]}
    pairs={(r.get("securityType") or "",r.get("securityType2") or "") for r in rows}
    classes={r.get("shareClassFIGI") for r in rows if r.get("shareClassFIGI")}
    listings=sorted({(r["exchCode"],r["ticker"]) for r in rows if r.get("exchCode") and r.get("ticker")})
    if pairs=={("Common Stock","Common Stock")} and len(classes)<=1:
        category,status="stock","classified"
    elif all(a=="ETP" for a,b in pairs) and len(classes)<=1:
        category,status="etp","subtype_unverified"
    elif pairs=={("ETP","Mutual Fund"),("Financial commodity spot.","Comdty")} and len(classes)==1:
        category,status="etp","subtype_unverified"
    else:
        category,status="unknown","review"
    return {"isin":isin,"category":category,"status":status,"listings":[{"exchange_code":e,"ticker":t} for e,t in listings],"share_class_count":len(classes),"raw_count":len(rows)}
