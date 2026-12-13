"""Candidate matching only; never assert CIK-to-LEI identity from names and tickers."""
import json
from gleif_search_join import normalize_name

def candidates(securities, sec):
    output=[]
    for security in securities:
        if security.get("issuer_mapping_status") != "unique":
            continue
        name=normalize_name((security.get("issuer_details") or {}).get("name",""))
        if not name:
            continue
        tickers={l["ticker"].upper() for l in security.get("listings",[])}
        matches=[r for r in sec if r["ticker"].upper() in tickers and normalize_name(r["name"])==name]
        ciks=sorted({r["cik"] for r in matches})
        output.append({"isin":security["isin"],"lei":security["issuer_lei"],
                       "candidate_ciks":ciks,"status":"candidate" if len(ciks)==1 else "ambiguous" if ciks else "unmatched",
                       "identity_verified":False,"evidence":matches})
    return output

def main():
    from pathlib import Path
    if not Path("sec_ticker_pilot.json").exists():
        print("SEC identity: skipped; SEC directory unavailable")
        return
    with open("security_master_pilot.json") as f:
        securities=json.load(f)
    with open("sec_ticker_pilot.json") as f:
        sec=json.load(f)
    result=candidates(securities,sec)
    print("SEC identity: "+json.dumps(result))
    Path("sec_identity_pilot.json").write_text(json.dumps(result),encoding="utf-8")

if __name__=="__main__":
    main()
