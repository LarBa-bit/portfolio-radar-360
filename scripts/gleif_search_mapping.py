"""Build an internal ISIN-to-issuer index from independent GLEIF sources."""
import csv
import io
import json
import re
import sqlite3
import zipfile
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.request import urlopen

def ingest(db, stream):
    reader=csv.DictReader(stream)
    fields={f.strip().upper():f for f in reader.fieldnames or []}
    if not {"ISIN","LEI"} <= fields.keys():
        raise ValueError("Unexpected mapping header")
    db.execute("CREATE TABLE mapping(isin TEXT, lei TEXT, PRIMARY KEY(isin,lei)) WITHOUT ROWID")
    batch=[]
    invalid=0
    for row in reader:
        isin=row[fields["ISIN"]].strip().upper()
        lei=row[fields["LEI"]].strip().upper()
        if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]",isin) or not re.fullmatch(r"[A-Z0-9]{20}",lei):
            invalid+=1
            continue
        batch.append((isin,lei))
        if len(batch)>=10000:
            db.executemany("INSERT OR IGNORE INTO mapping VALUES (?,?)",batch)
            batch.clear()
    db.executemany("INSERT OR IGNORE INTO mapping VALUES (?,?)",batch)
    db.execute("CREATE TABLE ambiguous_isins(isin TEXT PRIMARY KEY) WITHOUT ROWID")
    db.execute("INSERT INTO ambiguous_isins SELECT isin FROM mapping GROUP BY isin HAVING count(*)>1")
    db.execute("CREATE VIEW securities AS SELECT m.isin,m.lei FROM mapping m WHERE NOT EXISTS (SELECT 1 FROM ambiguous_isins a WHERE a.isin=m.isin)")
    db.execute("CREATE INDEX mapping_lei ON mapping(lei)")
    total=db.execute("SELECT count(DISTINCT isin) FROM mapping").fetchone()[0]
    unique=db.execute("SELECT count(*) FROM securities").fetchone()[0]
    if not unique:
        raise ValueError("No unique mappings")
    db.commit()
    return {"unique_isins":unique,"ambiguous_isins":total-unique,"invalid_rows":invalid}

def main():
    date=(datetime.now(timezone.utc)-timedelta(days=1)).date().isoformat()
    url="https://isinmapping.gleif.org/api/v2/isin-lei/"+date+"/download"
    with urlopen(url,timeout=90) as response:
        raw=response.read(150000001)
    if len(raw)>150000000:
        raise ValueError("Mapping archive too large")
    path=Path("gleif_search.sqlite")
    if path.exists():
        path.unlink()
    with sqlite3.connect(path) as db, zipfile.ZipFile(io.BytesIO(raw)) as archive:
        files=[f for f in archive.infolist() if f.filename.lower().endswith(".csv")]
        if len(files)!=1 or files[0].file_size>1000000000:
            raise ValueError("Unexpected mapping archive")
        with archive.open(files[0]) as member:
            result=ingest(db,io.TextIOWrapper(member,encoding="utf-8-sig"))
    print("International mapping: "+json.dumps({"source_date":date,**result}))

if __name__=="__main__":
    main()
