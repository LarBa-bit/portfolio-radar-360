"""Public SEC daily index metadata, separate from scored news."""
import json, os, re, sys, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

FORMS = {"8-K", "6-K", "10-Q", "10-K", "20-F"}
def parse_index(raw):
    rows = []
    for line in raw.splitlines():
        parts = line.split("|")
        if len(parts) != 5:
            continue
        cik, name, form, date, path = parts
        if form.removesuffix("/A") not in FORMS or not cik.isdigit() or not name.strip():
            continue
        if not re.fullmatch(r"edgar/data/\d+/\d{10}-\d{2}-\d{6}\.txt", path):
            continue
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            continue
        rows.append({"cik": cik, "company": name, "form": form, "date": date,
                     "url": "https://www.sec.gov/Archives/" + path[:-4] + "-index.html",
                     "source": "SEC EDGAR", "status": "filing_metadata"})
    return rows

def main():
    now = datetime.now(timezone.utc)
    errors, rows, successful = [], {}, 0
    agent = os.environ.get("SEC_USER_AGENT", "").strip()
    if not agent:
        errors.append("SEC_USER_AGENT missing")
    else:
        for offset in range(1, 8):
            day = now.date() - timedelta(days=offset)
            if day.weekday() >= 5:
                continue
            url = f"https://www.sec.gov/Archives/edgar/daily-index/{day.year}/QTR{(day.month-1)//3+1}/master.{day:%Y%m%d}.idx"
            try:
                with urlopen(Request(url, headers={"User-Agent": agent}), timeout=25) as response:
                    raw = response.read(15000000).decode("latin-1")
                if "CIK|Company Name|Form Type|Date Filed|Filename" not in raw:
                    raise ValueError("Invalid index")
                for row in parse_index(raw):
                    rows[row["url"]] = row
                successful += 1
            except HTTPError as exc:
                errors.append(f"{day}: HTTP {exc.code}")
                if exc.code in (403, 429):
                    break
            except Exception as exc:
                errors.append(f"{day}: {type(exc).__name__}")
            time.sleep(0.3)
    items = sorted(rows.values(), key=lambda r: (r["date"], r["url"]), reverse=True)
    result = {"updated": now.isoformat(), "window_days": 7, "successful_indexes": successful,
              "errors": errors, "items": items}
    Path("filings.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    print("SEC filings: " + json.dumps({"items": len(items), "successful_indexes": successful, "errors": errors}))

def self_test():
    sample = "123|Example Inc|8-K|2026-12-04|edgar/data/123/0000000123-26-000001.txt"
    row = parse_index(sample)[0]
    assert row["form"] == "8-K"
    assert row["url"].endswith("0000000123-26-000001-index.html")
    assert parse_index(sample.replace("8-K", "4")) == []
    assert parse_index(sample.replace("8-K", "6-K/A"))[0]["form"] == "6-K/A"
    assert parse_index(sample.replace("2026-12-04", "bad")) == []
    assert parse_index(sample.replace("edgar/data/", "https://bad/")) == []
    print("SEC filings self-test: 6 checks passed")

if __name__ == "__main__":
    self_test() if "--self-test" in sys.argv else main()
