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
    f = data["file"]["csv"]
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
        result={"status":"ok",**parse(json.loads(raw))}
    except Exception as exc:
        result={"status":"unavailable","error":str(exc)[:200]}
    Path("gleif_bulk_probe.json").write_text(json.dumps(result),encoding="utf-8")
    print("GLEIF bulk metadata: "+json.dumps(result))

if __name__=="__main__":
    main()
