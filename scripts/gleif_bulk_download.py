"""Manual bounded Golden Copy download and streaming CSV inspection."""
import csv
import io
import json
import time
import zipfile
import tempfile
import sqlite3
from gleif_search_join import join_issuers
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlparse

LIMIT=800_000_000
EXPANDED_LIMIT=12_000_000_000
FIELDS=("LEI","Entity.LegalName","Entity.LegalAddress.Country","Entity.EntityStatus","Registration.RegistrationStatus")

def main():
    start=time.monotonic()
    meta=json.loads(Path("gleif_bulk_probe.json").read_text())
    if meta["status"]!="ok" or not 0<meta["size_bytes"]<=LIMIT:
        raise ValueError("Missing or oversized metadata")
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"lei.zip"
        count=0
        with urlopen(meta["download_url"],timeout=90) as response, path.open("wb") as out:
            u=urlparse(response.geturl())
            if u.scheme!="https" or u.hostname not in ("goldencopy.gleif.org","leidata-preview.gleif.org"):
                raise ValueError("Unexpected final host")
            while True:
                chunk=response.read(1024*1024)
                if not chunk:
                    break
                count+=len(chunk)
                if count>LIMIT:
                    raise ValueError("Download limit exceeded")
                out.write(chunk)
        if count!=meta["size_bytes"]:
            raise ValueError("Download size mismatch")
        downloaded=time.monotonic()
        with zipfile.ZipFile(path) as archive:
            members=[f for f in archive.infolist() if f.filename.lower().endswith(".csv")]
            if len(members)!=1 or members[0].file_size>EXPANDED_LIMIT:
                raise ValueError("Unexpected archive")
            with archive.open(members[0]) as member:
                reader=csv.DictReader(io.TextIOWrapper(member,encoding="utf-8-sig",newline=""))
                missing=sorted(set(FIELDS)-set(reader.fieldnames or []))
                print("Golden Copy missing columns: "+json.dumps(missing))
                if missing:
                    raise ValueError("Required columns missing")
                print("Optional issuer columns missing: "+json.dumps(sorted({"Entity.LegalAddress.City","Entity.LegalForm.EntityLegalFormCode"}-set(reader.fieldnames or []))))
                alias_columns=[name for name in reader.fieldnames or [] if "otherentitynames" in name.lower() or "transliteratedotherentitynames" in name.lower()]
                print("Golden Copy alias columns: "+json.dumps(alias_columns))
                pilot_leis={"5299001OU9CSE29O6S05","TSI2PJM6EPETEQ4X1U25","HWUPKR0MPOU8FGXBT394","529900NOE80ZSJXIXI20"}
                rows=valid=0
                def counted():
                    nonlocal rows,valid
                    for row in reader:
                        rows+=1
                        if row["LEI"] and row["Entity.LegalName"]:
                            valid+=1
                        if row["LEI"] in pilot_leis:
                            print("Golden Copy pilot aliases: "+json.dumps({"lei":row["LEI"],"fields":{k:row[k] for k in alias_columns if row.get(k)}}))
                        yield row
                with sqlite3.connect("gleif_search.sqlite") as db:
                    coverage=join_issuers(db,counted())
                if rows!=meta["record_count"]:
                    raise ValueError("Record count mismatch")
            result={"rows":rows,"valid_rows":valid,"compressed_bytes":count,
                    "expanded_bytes":members[0].file_size,"download_seconds":round(downloaded-start,2),
                    "total_seconds":round(time.monotonic()-start,2)}
        print("International search coverage: "+json.dumps({**coverage,"database_bytes":Path("gleif_search.sqlite").stat().st_size}))
        print("Golden Copy pilot: "+json.dumps(result))
        Path("gleif_bulk_report.json").write_text(json.dumps(result),encoding="utf-8")

if __name__=="__main__":
    main()
