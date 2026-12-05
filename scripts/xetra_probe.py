"""Inspect public Xetra reference data before enabling issuer matching."""
import csv
import io
import json
from urllib.request import Request, urlopen

URL = "https://www.cashmarket.deutsche-boerse.com/resource/blob/1528/b52ea43a2edac92e8283d40645d1c076/data/t7-xetr-allTradableInstruments.csv"

def main():
    try:
        with urlopen(Request(URL, headers={"User-Agent": "PortfolioRadar360/1.0"}), timeout=30) as response:
            raw = response.read(15000001)
        if len(raw) > 15000000:
            raise ValueError("File too large")
        try:
            content = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            content = raw.decode("cp1252")
        for delimiter in (";", ",", "\t"):
            rows = list(csv.reader(io.StringIO(content), delimiter=delimiter))
            for i, row in enumerate(rows[:15]):
                if any(c.strip().upper() == "ISIN" for c in row) and len(row) >= 4:
                    print("Xetra header:", json.dumps(row, ensure_ascii=False))
                    print("Xetra data rows:", len(rows) - i - 1)
                    print("Xetra sample:", json.dumps(rows[i+1:i+4], ensure_ascii=False))
                    for j, field in enumerate(row):
                        if field.strip().casefold() in ("instrument type", "instrumenttype", "type"):
                            from collections import Counter
                            print("Xetra instrument types:", json.dumps(Counter(r[j] for r in rows[i+1:] if len(r)>j)))
                    return
        raise ValueError("CSV header not recognized")
    except Exception as exc:
        print("Xetra probe unavailable:", type(exc).__name__, str(exc))

if __name__ == "__main__":
    main()
