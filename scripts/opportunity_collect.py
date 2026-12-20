"""Conservative adapter for research hints, not trading signals."""
import json
import re
import os
from urllib.request import Request, urlopen
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path
from datetime import datetime, timezone
from opportunity import build
from opportunity_event_shadow import Comparison as OpportunityEventComparison, classify as expanded_classify, RULES as EXPANDED_RULES
from freshness_shadow import compare as compare_freshness
from sec_shadow import apply as apply_sec_shadow
from xetra_directory import load as load_xetra, merge as merge_xetra

PUBLIC_ISSUERS = [
    ("Siemens", "XETRA:SIE", ("siemens ag", "siemens")),
    ("SAP", "SAP", ("sap se", "sap")),
    ("ASML", "ASML", ("asml holding", "asml")),
    ("ABB", "SIX:ABBN", ("abb ltd", "abb")),
    ("Schneider Electric", "EURONEXT:SU", ("schneider electric",)),
    ("Vestas", "CPH:VWS", ("vestas wind systems", "vestas")),
    ("NVIDIA", "NVDA", ("nvidia corporation", "nvidia")),
    ("Broadcom", "AVGO", ("broadcom inc", "broadcom")),
    ("Palo Alto Networks", "PANW", ("palo alto networks",)),
    ("Rocket Lab", "RKLB", ("rocket lab",)),
    ("WiseTech Global", "ASX:WTC", ("wisetech global",)),
    ("Lynas Rare Earths", "ASX:LYC", ("lynas rare earths",)),
]

RULES = [
    ("major_order", r"\b(?:großauftr(?:ag|äge)|grossauftr(?:ag|a[eä]ge)|major contract|large order|contract award|wins (?:a |new )?contract|awarded a contract|erhält (?:einen )?auftrag|gewinnt (?:einen )?auftrag|sichert sich (?:einen )?auftrag|(?:secures|lands|signs) (?:a |new )?(?:multi-year |major |million-dollar )?(?:contract|order)|(?:erhält|bekommt) (?:staatliche )?fördermittel|(?:receives|secures|awarded) (?:a )?(?:government |federal )?grant)\b"),
    ("growth", r"\b(?:umsatzwachstum|gewinnwachstum|revenue growth|earnings growth|raises (?:its )?(?:guidance|outlook)|hebt (?:die |seine )?prognose an|(?:steigert|erhöht) (?:den |seinen )?(?:umsatz|gewinn)|(?:umsatz|gewinn) (?:steigt|wächst|verdoppelt sich)|(?:revenue|sales|profit|earnings) (?:rises?|grows?|jumps?|surges?|doubles?)|(?:reports|posts) (?:record revenue|record profit)|rekord(?:umsatz|gewinn)|eröffnet (?:ein |eine |einen )?(?:neues werk|neue fabrik|neuen standort)|opens (?:a )?new (?:factory|plant|production facility))\b"),
    ("innovation", r"\b(?:produktneuheit|neues produkt|new product|product launch|launches new|stellt neues produkt vor|(?:erhält|sichert sich) (?:ein )?patent|(?:granted|receives|secures) (?:a )?patent|stellt (?:eine )?neue technologie vor|unveils (?:a )?new technology)\b"),
    ("partnership", r"\b(?:strategische partnerschaft|kooperation|strategic partnership|strategic alliance|(?:schließt|vereinbart) (?:eine )?partnerschaft|(?:forms|signs|enters into) (?:a )?partnership|schließt (?:die )?übernahme ab|completes (?:its |the |an )?acquisition|erwirbt (?:eine )?(?:mehrheitsbeteiligung|minderheitsbeteiligung)|acquires (?:a )?(?:majority|minority) stake)\b"),
]
# Explicit completed research milestones; existing negative and identity filters apply.
RESEARCH_RULES = [
    ("major_order", r"\b(?:selected for (?:the |a )?(?:[\w’'-]+ ){0,5}(?:government|national|federal|public) (?:[\w’'-]+ ){0,5}(?:program(?:me)?|research initiative)|selected to lead (?:a |the )?(?:[\w’'-]+ ){0,8}(?:government|national|federal) (?:[\w’'-]+ ){0,5}consortium|(?:awarded|wins|secures) (?:a )?(?:research contract|research grant)|(?:für|fur) (?:ein |das )?(?:staatliches|nationales) (?:forschungsprogramm|förderprogramm) ausgewählt|erhält (?:einen )?forschungsauftrag)\b"),
    ("innovation", r"\b(?:achieves (?:a )?(?:major |key )?technological milestone|successfully demonstrates (?:a )?new technology|erreicht (?:einen )?technologischen meilenstein|demonstriert erfolgreich (?:eine )?neue technologie)\b"),
    ("partnership", r"\b(?:signs (?:a )?research collaboration agreement|enters into (?:a )?research partnership|vereinbart (?:eine )?forschungskooperation|schließt (?:eine )?forschungskooperation ab)\b"),
]
RULES.extend(RESEARCH_RULES)

# Explicit recipient structures only; do not treat arbitrary mentions as subjects.
RECIPIENT_RULES = [
    ("major_order", r"(?:millionenauftrag|großauftrag|grossauftrag|auftrag|(?:staatliche )?(?:fördermittel|förderung)) für {issuer}(?: bewilligt| erteilt)?"),
    ("major_order", r"(?:us-regierung|bundesregierung|regierung) vergibt (?:einen )?(?:grossauftrag|millionenauftrag|auftrag) an {issuer}"),
    ("major_order", r"(?:major contract|large order|(?:government |federal )?grant) (?:awarded to|for) {issuer}"),
    ("innovation", r"(?:neues )?patent für {issuer} erteilt"),
    ("innovation", r"(?:new )?patent granted to {issuer}"),
    ("growth", r"(?:rekordumsatz|rekordgewinn) bei {issuer}"),
    ("growth", r"record (?:revenue|profit) at {issuer}"),
]

def recipient_categories(title, matches):
    result = set()
    for alias, _ in matches:
        for category, pattern in RECIPIENT_RULES:
            if re.fullmatch(pattern.format(issuer=re.escape(alias)), title):
                result.add(category)
    return sorted(result)

def purchase_value(item):
    """Reported shares times price, in the reported currency, not assumed USD."""
    if item.get("kind") != "P":
        return None
    try:
        shares = Decimal(str(item.get("shares")))
        price = Decimal(str(item.get("price")))
        if not all(v.is_finite() and v > 0 and v.adjusted() <= 15 and v.adjusted() >= -12 for v in (shares, price)):
            return None
        with localcontext() as ctx:
            ctx.prec = 64
            return format(shares * price, "f")
    except (InvalidOperation, ValueError, TypeError):
        return None

def insider_activity(items, today):
    """Count observed buyer names and purchase days, not transaction rows."""
    from datetime import date
    groups = {}
    for item in items:
        ticker = item.get("ticker", "").strip().upper()
        owner = " ".join((item.get("owner") or "").casefold().split())
        url = item.get("url") or ""
        if item.get("kind") != "P" or not ticker or not owner or not url.startswith("https://www.sec.gov/"):
            continue
        try:
            day = date.fromisoformat(item.get("date") or "")
        except ValueError:
            continue
        if not 0 <= (today - day).days < 30:
            continue
        buyer = groups.setdefault(ticker, {}).setdefault(owner, {"days": set(), "filings": set(), "roles": set()})
        buyer["days"].add(day)
        buyer["filings"].add(url)
        role = (item.get("role") or "").strip()
        if role:
            buyer["roles"].add(role)
    result = {}
    for ticker, buyers in groups.items():
        details = []
        for owner, buyer in sorted(buyers.items()):
            details.append({"owner": owner, "purchase_days": sorted(d.isoformat() for d in buyer["days"]),
                            "filings": sorted(buyer["filings"]), "roles": sorted(buyer["roles"]),
                            "repeat_buyer": len(buyer["days"]) > 1 and len(buyer["filings"]) > 1})
        pairs = [(a, b) for i, a in enumerate(buyers.values()) for b in list(buyers.values())[i+1:]]
        cluster = any(abs((d-e).days) <= 7 for a,b in pairs for d in a["days"] for e in b["days"])
        result[ticker] = {"window_days": 30, "buyer_count": len(buyers),
                          "filing_count": len(set().union(*(b["filings"] for b in buyers.values()))),
                          "repeat_buyer_count": sum(d["repeat_buyer"] for d in details),
                          "cluster_within_7_days": cluster, "buyers": details}
    return result

def load_sec_directory():
    agent = os.environ.get("SEC_USER_AGENT", "").strip()
    if not agent:
        return [], "SEC user agent missing"
    try:
        req = Request("https://www.sec.gov/files/company_tickers.json", headers={"User-Agent": agent})
        with urlopen(req, timeout=30) as response:
            payload = json.loads(response.read(10000000))
        rows = [r for r in payload.values() if isinstance(r, dict)
                and isinstance(r.get("title"), str) and isinstance(r.get("ticker"), str)
                and isinstance(r.get("cik_str"), int)]
        if not rows:
            raise ValueError("Empty directory")
        return rows, None
    except Exception as exc:
        return [], "SEC directory unavailable: " + type(exc).__name__


def selected_event_categories(title, recipient, legacy, leading, event_mode):
    if event_mode == "legacy":
        return legacy
    expanded, _ = expanded_classify(title, recipient)
    # Retain only expanded categories with a directly led event for new signals.
    # An issuer leading a possessive or a headline naming another actor is not
    # enough (e.g. "Example's Subsidiary wins ...").
    direct = set(recipient)
    for alias in leading:
        tail = title[len(alias):]
        if not tail or not tail[0].isspace():
            continue
        tail = re.sub(r"^\s*\([\w:.\- ]{1,40}\)\s*", "", tail).lstrip()
        direct.update(category for category, pattern in EXPANDED_RULES
                      if re.match(pattern, tail, re.I))
    return sorted(expanded & (set(legacy) | direct))


def collect(news, insider, risk, directory=(), directory_error=None, xetra=(), xetra_error=None, rejected_samples=None, event_comparison=None, event_mode="legacy"):
    if event_mode not in ("legacy", "expanded"):
        raise ValueError("Invalid opportunity event mode")
    signals = []
    diagnostics = {key: {"total": 0, "unmatched": 0, "ambiguous": 0, "not_leading": 0, "recipient_matched": 0, "matched": 0, "negative_filter": 0, "no_rule": 0, "signal_headlines": 0, "categories": {}, "issuers": set()} for key in ("news", "risk")}
    def sample(reason, title, item, is_risk):
        if rejected_samples is None or is_risk:
            return
        bucket = rejected_samples.setdefault(reason, [])
        title = " ".join(title.split())[:500]
        if len(bucket) < 20 and not any(row["title"].casefold() == title.casefold() for row in bucket):
            bucket.append({"title": title, "source": str(item.get("source") or "")[:150], "url": str(item.get("url") or "")[:2000]})

    names = {}
    for item in insider.get("items", []):
        name = item.get("company", "").strip()
        ticker = item.get("ticker", "").strip().upper()
        if name and ticker:
            names.setdefault(name.casefold(), set()).add(ticker)
        if name and ticker and item.get("kind") == "P":
            signals.append(dict(company_id=ticker, company=name,
                category="insider_buy", event_id=item.get("url"),
                url=item.get("url"), date=item.get("date"), source="SEC Form 4",
                purchase_value=purchase_value(item), currency=None))
    aliases = {}
    for name, ids in names.items():
        short = re.sub(r"(?:[\s,.]+(?:inc|corp|corporation|ltd|limited|plc|co|ag|sa)\.?)+$", "", name).strip(" ,.")
        for alias in {name, short}:
            # Short generic single words are not inferred as aliases.
            if alias and (alias == name or len(alias.split()) >= 2):
                aliases.setdefault(alias, set()).update(ids)

    display_names = {}
    for name, ticker, variants in PUBLIC_ISSUERS:
        display_names[ticker] = name
        for alias in variants:
            aliases.setdefault(alias, set()).add(ticker)

    established = {ticker for ids in aliases.values() for ticker in ids}
    by_cik = {}
    for row in directory:
        by_cik.setdefault(row["cik_str"], []).append(row)
    added = set()
    for rows in by_cik.values():
        tickers = {row["ticker"].strip().upper() for row in rows}
        known = tickers & established
        if len(known) == 1:
            ticker = next(iter(known))
        elif len(tickers) == 1:
            ticker = next(iter(tickers))
        else:
            continue
        if not ticker:
            continue
        for row in rows:
            name = row["title"].strip()
            full = name.casefold()
            short = re.sub(r"(?:[\s,.]+(?:inc|corp|corporation|ltd|limited|plc|co|ag|sa)\.?)+$", "", full).strip(" ,.")
            for alias in {full, short}:
                if len(alias.split()) < 2 or len(alias) < 8:
                    continue
                aliases.setdefault(alias, set()).add(ticker)
                display_names.setdefault(ticker, name)
                added.add(ticker)
    xetra_added = merge_xetra(xetra, aliases, display_names)
    alias_index = {}
    for alias in aliases:
        first = re.search(r"\w+", alias)
        if first:
            alias_index.setdefault(first.group(), []).append(alias)

    def identity(title, stats, is_risk):
        normalized = title.casefold().strip()
        candidates = {alias for word in set(re.findall(r"\w+", normalized)) for alias in alias_index.get(word, [])}
        matches = [(alias, aliases[alias]) for alias in candidates
                   if re.search(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", normalized)]
        ids = set().union(*(ids for _, ids in matches))
        if len(ids) != 1:
            stats["ambiguous" if ids else "unmatched"] += 1
            return None
        # Require the issuer to lead the headline, not merely be mentioned.
        leading = [alias for alias, _ in matches
                   if re.match(re.escape(alias) + r"(?!\w)", normalized)]
        recipient = []
        if not leading:
            recipient = [] if is_risk else recipient_categories(normalized, matches)
            if not recipient:
                stats["not_leading"] += 1
                return None
            stats["recipient_matched"] += 1
        ticker = next(iter(ids))
        name = display_names.get(ticker) or next(name for name, values in names.items() if ticker in values)
        return name, ticker, recipient, leading
    for data, is_risk in [(news, False), (risk, True)]:
        stats = diagnostics["risk" if is_risk else "news"]
        for item in data.get("items", []):
            stats["total"] += 1
            title = item.get("title", "")
            source = item.get("source") or ""
            if source and title.endswith(" - " + source):
                title = title[:-(len(source) + 3)]
            before = stats["not_leading"]
            match = identity(title, stats, is_risk)
            if not match:
                if stats["not_leading"] > before:
                    sample("not_leading", title, item, is_risk)
                continue
            name, ticker, recipient, leading = match
            stats["matched"] += 1
            stats["issuers"].add(ticker)
            url = item.get("url")
            event = re.sub(r"\W+", " ", title.casefold()).strip()
            base = dict(company_id=ticker, company=name, event_id=event,
                        url=url, title=title, source=item.get("source"),
                        date=item.get("date"))
            if is_risk:
                stats["signal_headlines"] += 1
                level = item.get("level") or "unknown"
                stats["categories"][level] = stats["categories"].get(level, 0) + 1
                signals.append(dict(base, category="risk", risk_level=item.get("level")))
            elif not re.search(r"\b(?:kein|keine|verliert|verloren|gerücht|möglich|könnte|storniert|lost|loses|cancelled|canceled|rumor|rumour|could|may|no|not|denies|verliere|ohne|potential|possible|expected|expects|erwartet|geplant|plant|droht|declines|falls|rückgang|sinkt|verfehlt|misses|slows|slowdown|cuts|senkt|keinen|keinem|keiner|keines|nicht|angeblich|unbestätigt|spekulation|spekulationen|prüft|erwägt|verhandelt|verhandlungen|talks|considering|considers|plans|planning|seeks|seeking|bids|bid|reportedly|allegedly|unconfirmed|might|would|if|failed|fails|failure|delayed|delay|verschoben|scheitert|gescheitert|verzögert|enttäuscht|warns|warning|gewinnwarnung|profit warning|slower|schwächer|weniger|lower|despite|trotz|prediction|predicts|forecast|forecasts|analyst|analysts|analysten|kursziel|rejected|abgelehnt|withdrawn|widerrufen|unverified)\b", title, re.I):
                matched_rules = recipient or [category for category, pattern in RULES if re.search(pattern, title, re.I)]
                if event_comparison is not None:
                    event_comparison.observe(title,recipient,matched_rules,source=source,url=url)
                matched_rules = selected_event_categories(title, recipient, matched_rules, leading, event_mode)
                stats["signal_headlines" if matched_rules else "no_rule"] += 1
                if not matched_rules:
                    sample("no_rule", title, item, is_risk)
                for category in matched_rules:
                    stats["categories"][category] = stats["categories"].get(category, 0) + 1
                    signals.append(dict(base, category=category))
            else:
                stats["negative_filter"] += 1
                if event_comparison is not None:
                    event_comparison.observe(title,recipient,[],source=source,url=url)
                sample("negative_filter", title, item, is_risk)
    activity = insider_activity(insider.get("items", []), datetime.now(timezone.utc).date())
    rows = build(signals, activity)
    freshness = compare_freshness(signals, activity, news, rows, datetime.now(timezone.utc))
    for row in rows:
        row["insider_activity"] = activity.get(row["company_id"])
    for stats in diagnostics.values():
        stats["unique_issuers"] = len(stats.pop("issuers"))
    return {"updated": datetime.now(timezone.utc).isoformat(),
            "event_mode": event_mode,
            "freshness_shadow": freshness,
            "diagnostics": diagnostics,
            "directory": {"source": "SEC company_tickers.json", "rows": len(directory), "usable_issuers": len(added), "aliases": len(aliases), "error": directory_error},
            "xetra_directory": {"rows": len(xetra), "usable_instruments": xetra_added, "error": xetra_error},
            "coverage": "Limited SEC sample plus public aliases, SEC and Xetra directories when available; conservative headline attribution; unverified research hints",
            "errors": {key: data.get("errors", []) for key, data in
                       [("news", news), ("insider", insider), ("risk", risk)]},
            "items": rows}

if __name__ == "__main__":
    data = [json.loads(Path(p).read_text(encoding="utf-8"))
            for p in ("history/news.json" if Path("history/news.json").exists() else "news.json", "insider.json", "risk.json")]
    directory, directory_error = load_sec_directory()
    xetra, xetra_error = load_xetra()
    from risk_relationship import review_with_directory
    review_with_directory(data[2], directory, xetra, PUBLIC_ISSUERS)
    rejected_samples = {}
    event_comparison=OpportunityEventComparison()
    result = collect(*data, rejected_samples=rejected_samples, directory=directory, directory_error=directory_error, xetra=xetra, xetra_error=xetra_error,event_comparison=event_comparison, event_mode=os.environ.get("RADAR_EVENT_MODE", "legacy"))
    print(f"Opportunity event mode: {result['event_mode']}")
    if result["event_mode"] == "legacy":
        # Rehearse the full expanded scoring path with the same inputs;
        # only the legacy result is published until the switch is enabled.
        from risk import build as build_risk
        pilot = collect(data[0], data[1], build_risk(data[0], "expanded"),
                        directory=directory, directory_error=directory_error,
                        xetra=xetra, xetra_error=xetra_error, event_mode="expanded")
        old_scores = {r["company_id"]: r["score"] for r in result["items"]}
        new_scores = {r["company_id"]: r["score"] for r in pilot["items"]}
        print("Expanded event integration rehearsal: " + json.dumps({
            "legacy_candidates": len(old_scores), "expanded_candidates": len(new_scores),
            "added_candidates": len(new_scores.keys() - old_scores.keys()),
            "removed_candidates": len(old_scores.keys() - new_scores.keys()),
            "changed_scores": sum(old_scores[k] != new_scores[k] for k in old_scores.keys() & new_scores.keys()),
            "expanded_diagnostics": pilot["diagnostics"], "published_mode": "legacy"
        }, sort_keys=True))
    print('Opportunity event shadow: '+json.dumps(event_comparison.summary(),sort_keys=True,ensure_ascii=False))
    for sample in event_comparison.review_samples():
        print('Opportunity event review sample: '+json.dumps(sample,ensure_ascii=True))
    print("Xetra directory: " + json.dumps(result["xetra_directory"], sort_keys=True))
    print("Issuer directory: " + json.dumps(result["directory"], sort_keys=True))
    result["sec_shadow_coverage"] = apply_sec_shadow(result["items"], json.loads(Path("filings.json").read_text(encoding="utf-8")), directory, datetime.now(timezone.utc).date())
    freshness = result.pop("freshness_shadow")
    by_company = {row["company_id"]: row for row in freshness["items"]}
    for row in result["items"]:
        row["freshness_shadow"] = by_company.get(row["company_id"])
    result["freshness_shadow_coverage"] = {k:v for k,v in freshness.items() if k!="items"}
    Path("freshness_shadow.json").write_text(json.dumps(freshness, ensure_ascii=False), encoding="utf-8")
    print("Freshness shadow diagnostics: " + json.dumps({k:v for k,v in freshness.items() if k!="items"}))
    print("SEC shadow diagnostics: " + json.dumps(result["sec_shadow_coverage"]))
    Path("opportunity.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    print(f"Opportunity research hints: {len(result['items'])}")
    print("Opportunity diagnostics: " + json.dumps(result["diagnostics"], sort_keys=True))

    for reason in ("no_rule", "not_leading", "negative_filter"):
        samples = rejected_samples.get(reason, [])
        print(f"Rejected news samples {reason}: {len(samples)}")
        for entry in samples:
            print("Rejected news sample: " + json.dumps(entry, ensure_ascii=True))
