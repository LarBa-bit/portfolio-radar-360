"""Build an internal security directory; issuer links remain unverified."""
import json
from datetime import datetime, timezone
from pathlib import Path
from xetra_directory import load

def build(rows):
    grouped = {}
    for row in rows:
        grouped.setdefault(row["isin"], set()).add(row["name"])
    return [{"security_id": "ISIN:"+isin, "isin": isin,
             "names": sorted(names), "issuer_id": None,
             "mic": "XETR", "source": "Xetra",
             "identity_status": "security_only"}
            for isin, names in sorted(grouped.items())]

def main():
    rows, error = load()
    securities = build(rows)
    result = {"schema_version": 1,
              "attempted_at": datetime.now(timezone.utc).isoformat(),
              "status": "unavailable" if error or not securities else "ok",
              "error": error, "securities": securities}
    Path("company_directory.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    print("Company directory: "+json.dumps({"status":result["status"],"securities":len(securities),"error":error}))

if __name__ == "__main__":
    main()
