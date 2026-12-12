"""Inspect official Golden Copy metadata without downloading archives."""
import json
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse

URL = "https://goldencopy.gleif.org/api/v2/golden-copies/publishes/lei2/latest"

def parse(payload):
    data = payload["data"]
    if data["type"] != "lei2":
        raise ValueError("Unexpected dataset")
    f = data["full_file"]["csv"]
    if f["format"] != "csv" or f["record_count"] <= 0 or f["size"] <= 0:
        raise ValueError("Invalid CSV metadata")
    u = urlparse(f["url"])
    if u.scheme != "https" or u.hostname not in ("goldencopy.gleif.org","leidata-preview.gleif.org"):
        raise ValueError("Unexpected download host")
    return {"publish_date":data["publish_date"],"record_count":f["record_count"],
            "size_bytes":f["size"],"format":f["format"],"cdf_version":f.get("cdf_version"),
            "download_url":f["url"]}

def main():
    try:
        with urlopen(Request(URL,headers={"Accept":"application/json"}),timeout=30) as response:
            raw=response.read(2000001)
        if len(raw)>2000000:
            raise ValueError("Metadata too large")
        payload=json.loads(raw)
        def shape(value, depth=0):
            if depth>=5:
                return type(value).__name__
            if isinstance(value,dict):
                return {k:shape(v,depth+1) for k,v in list(value.items())[:40]}
            if isinstance(value,list):
                return [shape(value[0],depth+1)] if value else []
            return type(value).__name__
        print("GLEIF bulk response structure: "+json.dumps(shape(payload))[:12000])
        result={"status":"ok",**parse(payload)}
    except Exception as exc:
        result={"status":"unavailable","error":str(exc)[:200]}
    Path("gleif_bulk_probe.json").write_text(json.dumps(result),encoding="utf-8")
    print("GLEIF bulk metadata: "+json.dumps(result))

if __name__=="__main__":
    main()
