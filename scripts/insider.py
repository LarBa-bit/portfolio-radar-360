"""Limited market-wide SEC Form 4 sample; no portfolio data."""
import os, json, time, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta, date
from pathlib import Path
import re
import urllib.error
from isin_cik_pilot import issuer_cik

out = {"updated": datetime.now(timezone.utc).isoformat(), "items": [], "errors": [], "coverage": "Latest 100 Form 4 filings, not exhaustive"}
agent = os.environ.get("SEC_USER_AGENT", "").strip()
def get(url, timeout=12):
    if urllib.parse.urlparse(url).hostname != "www.sec.gov":
        raise ValueError("Unexpected host")
    time.sleep(0.25)
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": agent, "Accept-Encoding": "identity"}), timeout=timeout) as r:
        return r.read(4000000)
def filing_get(url):
    for attempt in range(3):
        try:
            return get(url)
        except (TimeoutError, urllib.error.URLError) as e:
            if isinstance(e, urllib.error.HTTPError) and e.code not in (408, 429, 500, 502, 503, 504):
                raise
            if attempt == 2:
                raise
            delay = 3 * (2 ** attempt)
            if isinstance(e, urllib.error.HTTPError):
                retry_after = e.headers.get("Retry-After", "")
                if retry_after.isdigit():
                    delay = max(delay, int(retry_after))
                if delay > 120:
                    raise
            print(f"Filing request retry {attempt + 1}/2 in {delay}s: {url}")
            time.sleep(delay)

def feed_form(entry):
    ns = '{http://www.w3.org/2005/Atom}'
    title = entry.findtext(ns + 'title', default='').strip()
    match = re.match(r'^([A-Z0-9][A-Z0-9 /.-]*?)\s+-\s+', title, re.I)
    title_type = match.group(1).upper() if match else ''
    categories = {c.get('term', '').strip().upper() for c in entry.findall(ns + 'category') if c.get('scheme', '').rstrip('/').endswith('edgar')}
    categories.discard('')
    if len(categories) > 1 or (categories and title_type and title_type not in categories):
        return ''
    return next(iter(categories), title_type)

stats = dict(found=0, loaded=0, fallback=0, failed=0, parsed_transactions=0)
def alternative_index(href):
    parsed = urllib.parse.urlparse(href)
    match = re.fullmatch(r"/Archives/edgar/data/(\d+)/(\d{18})/(\d{10}-\d{2}-\d{6})-index\.htm", parsed.path)
    if parsed.hostname != "www.sec.gov" or not match:
        return None
    cik, directory, accession = match.groups()
    if directory != accession.replace("-", ""):
        return None
    filer = str(int(accession[:10]))
    if filer == cik:
        return None
    return f"https://www.sec.gov/Archives/edgar/data/{filer}/{directory}/{accession}-index.htm"

def load_ownership(href):
    original = href
    try:
        html = filing_get(href).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        alternative = alternative_index(href)
        if e.code != 404 or not alternative:
            raise
        href = alternative
        html = filing_get(href).decode("utf-8", "replace")
    # SEC filing detail header identifies the actual submission type.
    form = re.search(r"""class=["']formName["'][^>]*>\s*Form\s+([A-Z0-9/-]+)\s*(?:-|<)""", html, re.I)
    if form:
        form_type = form.group(1).upper()
        if form_type not in ("4", "4/A"):
            print(f"Skipping non-Form-4 filing ({form_type}): {href}")
            return None
    paths = re.findall(r'href=["\']([^"\']+\.xml)["\']', html, re.I)
    candidates = []
    for path in paths:
        url = urllib.parse.urljoin(href, path)
        parsed = urllib.parse.urlparse(url)
        if parsed.hostname != "www.sec.gov" or not parsed.path.startswith("/Archives/"):
            continue
        # SEC rendered XML links contain an xslF345X directory.
        raw_path = re.sub(r"/xsl[^/]+/", "/", parsed.path, flags=re.I)
        raw_url = parsed._replace(path=raw_path).geturl()
        if raw_url not in candidates:
            candidates.append(raw_url)
    if not candidates:
        raise ValueError("XML not found")
    failures = []
    for url in candidates:
        try:
            doc = ET.fromstring(filing_get(url))
            if doc.tag == "ownershipDocument":
                if href != original:
                    stats["fallback"] += 1
                return doc, href
            failures.append("Unexpected XML")
        except (ET.ParseError, TimeoutError, urllib.error.URLError, ValueError) as e:
            failures.append(f"{type(e).__name__}: {e}")
    raise ValueError("No usable ownership XML: " + "; ".join(failures))

def val(node, path):
    return node.findtext(path, default="").strip()
try:
    if not agent or "@" not in agent:
        raise ValueError("SEC_USER_AGENT contact not configured")
    entries = []
    def collect_feed(params, timeout=12):
        url = "https://www.sec.gov/cgi-bin/browse-edgar?" + urllib.parse.urlencode(params)
        root = ET.fromstring(get(url, timeout=timeout))
        return root.findall("{http://www.w3.org/2005/Atom}entry")
    try:
        entries.extend(collect_feed({"action":"getcurrent","type":"4","owner":"only","count":100,"output":"atom"}))
        if not entries:
            out["errors"].append("Market feed empty")
    except Exception:
        out["errors"].append("Market feed unavailable")
    tickers = list(dict.fromkeys(t.strip().upper() for t in os.environ.get("SEC_WATCHLIST","").split(",") if t.strip()))
    if not tickers:
        out["errors"].append("Targeted collection not configured")
    successful = 0
    targeted_links = {}
    targeted_counts = {}
    for number, ticker in enumerate(tickers[:25], 1):
        try:
            if not re.fullmatch(r"[A-Z0-9.-]{1,15}", ticker):
                raise ValueError("Invalid ticker")
            for attempt in range(3):
                try:
                    targeted = collect_feed({"action":"getcompany","CIK":ticker,"type":"4","owner":"include","count":40,"output":"atom"}, timeout=25)
                    break
                except (TimeoutError, urllib.error.URLError) as e:
                    is_timeout = isinstance(e, TimeoutError) or isinstance(getattr(e, "reason", None), TimeoutError)
                    if not is_timeout or attempt == 2:
                        raise
                    delay = 3 * (2 ** attempt)
                    print(f"Targeted feed #{number}: timeout, retry {attempt + 1}/2 in {delay}s")
                    time.sleep(delay)
            entries.extend(targeted)
            successful += 1
            targeted_counts[number] = 0
            for entry in targeted:
                link = entry.find("{http://www.w3.org/2005/Atom}link")
                if link is not None and link.get("href"):
                    targeted_links.setdefault(link.get("href"), set()).add(number)
            print(f"Targeted feed #{number}: OK, {len(targeted)} filings")
        except Exception as e:
            reason = type(e).__name__
            if isinstance(e, urllib.error.HTTPError):
                reason += f" HTTP {e.code}"
            print(f"Targeted feed #{number}: FAILED ({reason})")
            out["errors"].append("Targeted feed unavailable")
    print(f"Targeted feeds completed: {successful}/{len(tickers[:25])}")
    seen = set()
    for entry in entries:
        link = entry.find("{http://www.w3.org/2005/Atom}link")
        if link is None or not link.get("href"):
            continue
        href = link.get("href")
        if href in seen:
            continue
        form_type = feed_form(entry)
        if form_type and form_type not in ("4", "4/A"):
            print(f"Skipping non-Form-4 feed entry ({form_type}): {href}")
            continue
        seen.add(href)
        stats["found"] += 1
        try:
            loaded = load_ownership(href)
            if loaded is None:
                continue
            doc, resolved_href = loaded
            if val(doc, "documentType").upper() not in ("4", "4/A"):
                if val(doc, "documentType"):
                    print(f"Skipping non-Form-4 ownership document: {href}")
                    continue
                raise ValueError("Missing ownership document type")
            stats["loaded"] += 1
            owners = doc.findall("reportingOwner")
            for tx in doc.findall("nonDerivativeTable/nonDerivativeTransaction"):
                kind = val(tx,"transactionCoding/transactionCode")
                if kind not in ("P","S"):
                    continue
                for number in targeted_links.get(href, ()):
                    targeted_counts[number] += 1
                out["items"].append({"issuer_cik":issuer_cik(doc),"company":val(doc,"issuer/issuerName"),"ticker":val(doc,"issuer/issuerTradingSymbol"),"owner": "; ".join(val(o,"reportingOwnerId/rptOwnerName") for o in owners),"role":"; ".join(val(o,"reportingOwnerRelationship/officerTitle") or ("Director" if val(o,"reportingOwnerRelationship/isDirector") in ("1","true") else "Other reporting owner") for o in owners),"date":val(tx,"transactionDate/value"),"kind":kind,"shares":val(tx,"transactionAmounts/transactionShares/value"),"price":val(tx,"transactionAmounts/transactionPricePerShare/value"),"url":resolved_href})
                stats["parsed_transactions"] += 1
        except Exception as e:
            stats["failed"] += 1
            detail = f"{type(e).__name__}: {e}"
            print(f"Filing unavailable: {href} | {detail}")
            out["errors"].append(f"Filing unavailable: {href} | {detail}")
    for number, count in targeted_counts.items():
        print(f"Targeted feed #{number}: {count} parsed P/S transactions before history filtering")
except Exception as e:
    out["errors"].append(type(e).__name__ + ": collection failed")
history = Path("history/insider.json")
cutoff = datetime.now(timezone.utc).date() - timedelta(days=29)
previous = []
if history.exists():
    previous = json.loads(history.read_text(encoding="utf-8"))["items"]
merged = {}
for item in previous + out["items"]:
    try:
        if not cutoff <= date.fromisoformat(item["date"]) <= datetime.now(timezone.utc).date():
            continue
    except (ValueError, KeyError, TypeError):
        continue
    accession = re.search(r"\d{10}-\d{2}-\d{6}", item["url"])
    key = (accession.group() if accession else item["url"], *[item.get(k) for k in ("company","owner","date","kind","shares","price")])
    merged[key] = item
out["items"] = sorted(merged.values(), key=lambda x: x["date"], reverse=True)
stats["previous_history"] = len(previous)
stats["retained_transactions"] = len(out["items"])
out["retrieval_stats"] = stats
print("SEC retrieval statistics:", json.dumps(stats))
out["coverage"] = "Rolling 30 calendar days of collected market and targeted SEC samples, not exhaustive"
history.parent.mkdir(exist_ok=True)
history.write_text(json.dumps(out,ensure_ascii=False),encoding="utf-8")
Path("insider.json").write_text(json.dumps(out,ensure_ascii=False),encoding="utf-8")
