"""Internal GLEIF coverage pilot; never modifies production identities."""
import csv
import io
import json
import re
import zipfile
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.request import urlopen

def summarize(stream, wanted, mapping=None):
    reader = csv.DictReader(stream)
    fields = {f.strip().upper(): f for f in (reader.fieldnames or [])}
    if not {"ISIN", "LEI"} <= fields.keys():
        raise ValueError("Unexpected mapping header")
    matches = {}
    count = 0
    for row in reader:
        count += 1
        isin = row[fields["ISIN"]].strip().upper()
        lei = row[fields["LEI"]].strip().upper()
        if isin in wanted and re.fullmatch(r"[A-Z0-9]{20}", lei):
            matches.setdefault(isin, set()).add(lei)
    if not count:
        raise ValueError("Empty mapping")
    unique = {k:next(iter(v)) for k,v in matches.items() if len(v)==1}
    if mapping is not None:
        mapping.update(unique)
    return {"total":len(wanted), "matched":len(unique),
            "ambiguous":sum(len(v)>1 for v in matches.values()),
            "missing":len(wanted-matches.keys()),
            "issuers":len(set(unique.values())),
            "coverage_pct":round(100*len(unique)/len(wanted),2) if wanted else None}

def main():
    result = {"status":"unavailable"}
    mapping = {}
    try:
        directory = json.loads(Path("company_directory.json").read_text())
        wanted = {r["isin"] for r in directory["securities"]}
        if not wanted:
            raise ValueError("No directory")
        date = (datetime.now(timezone.utc)-timedelta(days=1)).date().isoformat()
        result["source_date"] = date
        url = "https://isinmapping.gleif.org/api/v2/isin-lei/"+date+"/download"
        with urlopen(url, timeout=90) as response:
            raw = response.read(150000001)
        if len(raw)>150000000:
            raise ValueError("Archive too large")
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            files = [f for f in archive.infolist() if f.filename.lower().endswith(".csv")]
            if len(files)!=1 or files[0].file_size>1000000000:
                raise ValueError("Unexpected archive")
            with archive.open(files[0]) as member:
                result.update(summarize(io.TextIOWrapper(member,encoding="utf-8-sig"),wanted,mapping))
        result.update(status="ok",directory_status=directory["status"])
    except Exception as exc:
        result.update(status="unavailable",error=str(exc)[:200])
    Path("gleif_candidate.json").write_text(json.dumps({**result,"mapping":mapping if result["status"]=="ok" else {}}),encoding="utf-8")
    Path("gleif_probe.json").write_text(json.dumps(result),encoding="utf-8")
    print("GLEIF probe: "+json.dumps(result))

if __name__ == "__main__":
    main()
