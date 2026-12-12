"""Public SEC daily index metadata, separate from scored news."""
import gzip, json, os, re, sys, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

FORMS = {"8-K", "6-K", "10-Q", "10-K", "20-F"}
def parse_index(raw, diagnostics=None):
    from collections import Counter
    stats = Counter()
    examples = {}
    rows = []
    for line in raw.splitlines():
        parts = [part.strip() for part in line.split("|")]
        if len(parts) != 5:
            continue
        cik, name, form, date, path = parts
        if not cik.isdigit():
            continue
        stats["records"] += 1
        if form.removesuffix("/A") not in FORMS or not name.strip():
            stats["other_form_or_missing_name"] += 1
            continue
        path = path.removeprefix("/").removeprefix("Archives/")
        match = re.fullmatch(r"edgar/data/(\d+)/(?:\d{18}/)?(\d{10}-\d{2}-\d{6})(?:\.txt|-index\.html?)", path)
        if not match:
            stats["invalid_path"] += 1
            examples.setdefault("path", path[:160])
            continue
        parsed = None
        for fmt in ("%Y-%m-%d", "%Y%m%d", "%Y/%m/%d"):
            try:
                parsed = datetime.strptime(date, fmt).date().isoformat()
                break
            except ValueError:
                pass
        if parsed is None:
            stats["invalid_date"] += 1
            examples.setdefault("date", date[:40])
            continue
        date = parsed
        folder, accession = match.groups()
        url = f"https://www.sec.gov/Archives/edgar/data/{folder}/{accession.replace('-', '')}/{accession}-index.htm"
        stats["accepted"] += 1
        rows.append({"cik": cik, "company": name, "form": form, "date": date,
                     "url": url,
                     "source": "SEC EDGAR", "status": "filing_metadata"})
    if diagnostics is not None:
        diagnostics.update({"counts": dict(stats), "examples": examples})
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
    diagnostics = {}
    rows = parse_index(decode_index(payload), diagnostics)
    print("SEC index parse: " + json.dumps(diagnostics))
    if not diagnostics["counts"].get("records"):
        raise ValueError("No index records recognized")
    return rows

def retain_metadata(rows, previous, now, incomplete):
    cutoff = (now.date() - timedelta(days=7)).isoformat()
    today = now.date().isoformat()
    merged = dict(rows)
    if incomplete:
        for row in previous.get("items", []):
            if cutoff <= row["date"] < today and row["url"] not in merged:
                merged[row["url"]] = dict(row, cached_metadata=True)
    return sorted(merged.values(), key=lambda r: (r["date"], r["url"]), reverse=True)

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
                parsed = fetch_index(url, agent)
                matching = [row for row in parsed if row["date"] == day.isoformat()]
                print(f"SEC daily {day}: {len(parsed)} accepted, {len(matching)} date matches")
                if not matching:
                    missing.add(day)
                    errors.append(f"{day}: no matching target filings; checking quarterly index")
                for row in matching:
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
                        blocked = True
                        break
                except Exception as exc:
                    errors.append(f"Quarter {year}/{quarter}: {type(exc).__name__}: {exc}")
                time.sleep(0.3)
    cache = Path("history/filings_metadata.json")
    try:
        previous = json.loads(cache.read_text(encoding="utf-8"))
        if not isinstance(previous, dict) or not isinstance(previous.get("items"), list):
            previous = {}
    except (OSError, ValueError):
        previous = {}
    items = retain_metadata(rows, previous, now, bool(errors))
    cached_count = sum(bool(x.get("cached_metadata")) for x in items)
    last_success = now.isoformat() if successful or fallback_indexes else previous.get("last_success")
    cache.parent.mkdir(exist_ok=True)
    cache.write_text(json.dumps({"items": items, "last_success": last_success}, ensure_ascii=False), encoding="utf-8")
    result = {"updated": now.isoformat(), "window_days": 7, "successful_indexes": successful,
              "errors": errors, "fallback_indexes": fallback_indexes, "items": items,
              "cached_count": cached_count, "last_success": last_success, "access_blocked": blocked,
              "retrieval_status": "partial" if errors and (successful or fallback_indexes) else "unavailable" if errors else "ok"}
    Path("filings.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    print("SEC filings: " + json.dumps({"items": len(items), "successful_indexes": successful, "fallback_indexes": fallback_indexes, "errors": errors}))

def self_test():
    sample = "123|Example Inc|8-K|2026-12-04|edgar/data/123/0000000123-26-000001.txt"
    row = parse_index(sample)[0]
    assert row["form"] == "8-K"
    assert row["url"] == "https://www.sec.gov/Archives/edgar/data/123/000000012326000001/0000000123-26-000001-index.htm"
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
    assert parse_index(sample.replace("2026-12-04", "20261204"))[0]["date"] == "2026-12-04"
    assert parse_index(sample.replace("2026-12-04", "2026/12/04"))[0]["date"] == "2026-12-04"
    assert parse_index(sample.replace("edgar/data/", "/Archives/edgar/data/")) == [row]
    assert parse_index(sample.replace("123/0000000123-", "123/000000012326000001/0000000123-")) == [row]
    diag = {}
    parse_index(sample.replace("2026-12-04", "bad"), diag)
    assert diag["counts"]["invalid_date"] == 1
    now = datetime(2026, 12, 5, tzinfo=timezone.utc)
    assert retain_metadata({}, {"items":[row]}, now, True)[0]["cached_metadata"]
    assert retain_metadata({}, {"items":[row]}, now, False) == []
    assert retain_metadata({row["url"]:row}, {"items":[row]}, now, True) == [row]
    assert retain_metadata({}, {"items":[dict(row,date="2026-11-20")]}, now, True) == []
    print("SEC filings self-test: 19 checks passed")

if __name__ == "__main__":
    self_test() if "--self-test" in sys.argv else main()
