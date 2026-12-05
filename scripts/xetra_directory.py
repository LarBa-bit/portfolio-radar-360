"""Conservative Xetra equity directory."""
import csv
import io
import re
from urllib.request import Request, urlopen
from xetra_probe import URL

def parse(raw):
    try:
        content = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        content = raw.decode("cp1252")
    required = ("Product Status", "Instrument Status", "Instrument", "ISIN", "Instrument Type", "MIC Code")
    for delimiter in (";", ",", "\t"):
        rows = csv.reader(io.StringIO(content), delimiter=delimiter)
        for i, row in enumerate(rows):
            if i >= 15:
                break
            fields = [v.strip() for v in row]
            if not all(k in fields for k in required):
                continue
            result = {}
            for values in rows:
                d = dict(zip(fields, values))
                if any(d.get(k, "").strip().casefold() != "active" for k in required[:2]):
                    continue
                if d.get("Instrument Type") != "CS" or d.get("MIC Code") != "XETR":
                    continue
                isin = d.get("ISIN", "").strip().upper()
                name = d.get("Instrument", "").strip()
                if re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", isin) and name:
                    result.setdefault(isin, {"isin": isin, "name": name})
            if not result:
                raise ValueError("No active equities")
            return list(result.values())
    raise ValueError("Unknown Xetra header")

def load():
    try:
        with urlopen(Request(URL, headers={"User-Agent": "PortfolioRadar360/1.0"}), timeout=30) as response:
            raw = response.read(15000001)
        if len(raw) > 15000000:
            raise ValueError("File too large")
        return parse(raw), None
    except Exception as exc:
        return [], "Xetra unavailable: " + type(exc).__name__

def merge(rows, aliases, display_names):
    # Never infer cross-listing identity from a ticker. Exact name collisions
    # are excluded from new Xetra attribution rather than merged speculatively.
    candidates = {}
    for row in rows:
        full = row["name"].casefold().strip()
        short = re.sub(r"(?:[\s,.]+(?:ag|se|sa|nv|plc|ltd|inc|corp|inh\.akt\.|nam\.akt\.|inh\.|na\.))+$", "", full).strip(" ,.")
        for alias in {full, short}:
            if len(alias) >= 8 and len(alias.split()) >= 2:
                candidates.setdefault(alias, set()).add(row["isin"])
    blocked = set().union(*(ids for alias, ids in candidates.items() if alias in aliases or len(ids) != 1))
    added = set()
    for alias, ids in candidates.items():
        if alias in aliases or len(ids) != 1:
            continue
        isin = next(iter(ids))
        # If any variant overlaps an established issuer, skip this instrument.
        if isin in blocked:
            continue
        key = "ISIN:" + isin
        aliases[alias] = {key}
        added.add(isin)
    for row in rows:
        if row["isin"] in added:
            display_names["ISIN:" + row["isin"]] = row["name"]
    return len(added)
