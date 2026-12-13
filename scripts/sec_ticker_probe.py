"""Read public SEC ticker directory; never infer ISIN or LEI from CIK."""
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen

URL = "https://www.sec.gov/files/company_tickers_exchange.json"

def parse(payload):
    fields = payload["fields"]
    required = ("cik", "name", "ticker", "exchange")
    if not set(required) <= set(fields):
        raise ValueError("Unexpected SEC fields")
    records = {}
    for row in payload["data"]:
        item = dict(zip(fields, row))
        cik = str(item["cik"])
        name = str(item["name"] or "").strip()
        ticker = str(item["ticker"] or "").strip().upper()
        exchange = str(item["exchange"] or "").strip()
        if not cik.isdigit() or len(cik)>10 or not name or not ticker:
            continue
        key = (cik.zfill(10), ticker, exchange)
        records[key] = dict(cik=key[0], name=name, ticker=ticker, exchange=exchange, source="SEC")
    if not records:
        raise ValueError("Empty SEC directory")
    return [records[k] for k in sorted(records)]

def main():
    agent = os.environ.get("SEC_USER_AGENT", "").strip()
    if not agent:
        print("SEC probe: "+json.dumps({"status":"not_configured","reason":"Set SEC_USER_AGENT to project name and real contact email"}))
        return
    try:
        with urlopen(Request(URL, headers={"User-Agent":agent,"Accept":"application/json"}),timeout=30) as response:
            raw = response.read(20000001)
        if len(raw)>20000000:
            raise ValueError("SEC response too large")
        records = parse(json.loads(raw))
    except Exception as exc:
        print("SEC probe: "+json.dumps({"status":"unavailable","error":str(exc)[:200]}))
        return
    Path("sec_ticker_pilot.json").write_text(json.dumps(records),encoding="utf-8")
    print("SEC probe: "+json.dumps({"status":"ok","records":len(records),"issuers":len({r["cik"] for r in records}),"exchanges":sorted({r["exchange"] for r in records}),"examples":[r for r in records if r["ticker"] in ("AAPL","MSFT","AMZN")]}))

if __name__=="__main__":
    main()
