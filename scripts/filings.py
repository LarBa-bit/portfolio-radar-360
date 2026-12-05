"""Public SEC daily index metadata, separate from scored news."""
import gzip, json, os, re, sys, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

FORMS = {"8-K", "6-K", "10-Q", "10-K", "20-F"}
def parse_index(raw):
    rows = []
    for line in raw.splitlines():
        parts = [part.strip() for part in line.split("|")]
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

def decode_index(payload):
    if payload.startswith(b"\x1f\x8b"):
        payload = gzip.decompress(payload)
    raw = payload.decode("latin-1")
    for line in raw.splitlines():
        fields = [re.sub(r"\s+", "", part).lower() for part in line.split("|")]
        if fields == ["cik", "companyname", "formtype", "datefiled", "filename"]:
            return raw
    raise ValueError("Unrecognized SEC index header")

def fetch_index(url, agent):
    with urlopen(Request(url, headers={"User-Agent": agent, "Accept-Encoding": "gzip"}), timeout=45) as response:
        payload = response.read(100000001)
        print(f"SEC index response: {response.status}, {response.headers.get('Content-Type', 'unknown')}, {len(payload)} bytes")
    if len(payload) > 100000000:
        raise ValueError("Index exceeds size limit")
    return parse_index(decode_index(payload))

def main():
    now = datetime.now(timezone.utc)
    errors, rows, successful = [], {}, 0
    missing = set()
    blocked = False
    fallback_indexes = 0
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
                for row in fetch_index(url, agent):
                    if row["date"] == day.isoformat():
                        rows[row["url"]] = row
                successful += 1
            except HTTPError as exc:
                missing.add(day)
                errors.append(f"{day}: HTTP {exc.code}")
                if exc.code in (403, 429):
                    blocked = True
                    break
            except Exception as exc:
                missing.add(day)
                errors.append(f"{day}: {type(exc).__name__}: {exc}")
            time.sleep(0.3)
        if missing and not blocked:
            for year, quarter in sorted({(d.year, (d.month-1)//3+1) for d in missing}):
                url = f"https://www.sec.gov/Archives/edgar/full-index/{year}/QTR{quarter}/master.idx"
                try:
                    dates = {d.isoformat() for d in missing if d.year == year and (d.month-1)//3+1 == quarter}
                    for row in fetch_index(url, agent):
                        if row["date"] in dates:
                            rows[row["url"]] = row
                    fallback_indexes += 1
                except HTTPError as exc:
                    errors.append(f"Quarter {year}/{quarter}: HTTP {exc.code}")
                    if exc.code in (403, 429):
                        break
                except Exception as exc:
                    errors.append(f"Quarter {year}/{quarter}: {type(exc).__name__}: {exc}")
                time.sleep(0.3)
    items = sorted(rows.values(), key=lambda r: (r["date"], r["url"]), reverse=True)
    result = {"updated": now.isoformat(), "window_days": 7, "successful_indexes": successful,
              "errors": errors, "fallback_indexes": fallback_indexes, "items": items}
    Path("filings.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    print("SEC filings: " + json.dumps({"items": len(items), "successful_indexes": successful, "fallback_indexes": fallback_indexes, "errors": errors}))

def self_test():
    sample = "123|Example Inc|8-K|2026-12-04|edgar/data/123/0000000123-26-000001.txt"
    row = parse_index(sample)[0]
    assert row["form"] == "8-K"
    assert row["url"].endswith("0000000123-26-000001-index.html")
    assert parse_index(sample.replace("8-K", "4")) == []
    assert parse_index(sample.replace("8-K", "6-K/A"))[0]["form"] == "6-K/A"
    assert parse_index(sample.replace("2026-12-04", "bad")) == []
    assert parse_index(sample.replace("edgar/data/", "https://bad/")) == []
    header = "CIK|Company Name|Form Type|Date Filed|File Name\n"
    assert len(parse_index(decode_index((header + sample).encode()))) == 1
    assert len(parse_index(decode_index(gzip.compress((header + sample).encode())))) == 1
    assert len(parse_index(decode_index((header.replace("File Name", "Filename") + sample).encode()))) == 1
    try:
        decode_index(b"<html>Access denied</html>")
    except ValueError:
        pass
    else:
        raise AssertionError("HTML accepted as index")
    print("SEC filings self-test: 10 checks passed")

if __name__ == "__main__":
    self_test() if "--self-test" in sys.argv else main()
