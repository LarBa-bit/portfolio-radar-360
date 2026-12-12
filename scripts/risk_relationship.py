"""Experimental headline relationship hints, relative to an explicit headline subject."""
import json
import re
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal
from itertools import combinations
from pathlib import Path

NAME = r"[\w][\w.& -]{0,65}?"
DIRECT = re.compile(r"^(?P<subject>"+NAME+r")\s+(?:meldet|veröffentlicht|spricht|reports|issues)\s+(?:eine?\s+|a\s+)?(?:gewinnwarnung|profit warning)\b",re.I)
INDIRECT = re.compile(r"^(?P<subject>"+NAME+r"):\s*(?:drastische\s+)?(?:gewinnwarnung|profit warning)\s+(?:von|from)\s+(?P<actor>"+NAME+r")\s+(?:belastet|trifft|weighs on|hits)\b",re.I)
SECTOR = re.compile(r"^(?:branchenweit|sektorweit|industry-wide|sector-wide)\s*[:–-]?\s*(?:gewinnwarnungen|lieferengpässe|produktionsstopps|profit warnings|supply disruptions)\b",re.I)
UNCERTAIN = re.compile(r"\b(?:keine?|nicht|no|not|could|might|may|könnte|angeblich|möglicherweise|dementiert|denied|abgewendet|averted)\b|\?",re.I)


EXTRA_DIRECT = re.compile(r"^(?P<subject>"+NAME+r")\s+(?:meldet\s+(?:eine?\s+)?(?:bilanzprobleme|lieferengpässe|produktionsstopp|finanzierungsschwierigkeiten|auftragsverlust)|beantragt\s+insolvenz|senkt\s+(?:die |seine )?(?:ergebnis|umsatz|gewinn)prognose|verliert\s+(?:einen |den )?(?:großauftrag|auftrag)|reports\s+(?:accounting fraud|production delays|financing difficulties|supply disruptions)|files\s+for\s+bankruptcy|cuts\s+(?:its )?(?:earnings|revenue|profit)\s+(?:forecast|guidance)|faces\s+(?:regulatory investigation|sec investigation)|loses\s+(?:a |its )?(?:major|key)\s+customer)\b",re.I)
EXTRA_INDIRECT = re.compile(r"^(?P<subject>"+NAME+r"):\s*(?:insolvenz|produktionsstopp|auftragsverlust|prognosesenkung|lieferengpässe|bankruptcy|production halt)\s+(?:von|from|bei|at)\s+(?P<actor>"+NAME+r")\s+(?:belastet|trifft|weighs on|hits)\b",re.I)
ANALYST = re.compile(r"\b(?:aktienanalyse|analyst(?:en|s)?|kursziel|price target|broker rating|downgrade)\b",re.I)
def source_hint(title):
    return "analyst_context" if isinstance(title,str) and ANALYST.search(title) else "unverified_headline"
def valid_name(name):
    return not re.search(r"\b(?:und|and|oder|or|analyst(?:en|s)?|branche|sector|industry|markt|market)\b",name,re.I)


REPORT_DIRECT = re.compile(r"^(?P<subject>"+NAME+r")\s+(?:(?P<quarterly_report_delay>delays\s+(?:its\s+)?10-q(?:\s+(?:report|filing))?|verschiebt\s+(?:den\s+|seinen\s+)?quartalsbericht)|acknowledges\s+[\"“]?material weaknesses in its internal control(?: over financial reporting)?|meldet\s+schwächen\s+in\s+(?:den\s+)?finanzkontrollen)\b",re.I)
# Only detach an explicitly separate explanatory question after a complete assertion.
FOLLOWUP = re.compile(r"[.:]\s+(?:what went wrong|what else (?:do|don't) investors know|was ist passiert|was bedeutet das)\?\s*(?: - [^?]+)?$",re.I)
QUALIFIER = re.compile(r"\b(?:expected|expects|fears|rumou?rs?|reportedly|erwartet|befürchtet|gerüchte|soll|would|will|if|falls)\b",re.I)


# Explicit aggregate subjects only; a mention of rates or jobs is insufficient.
MACRO_RULES = [
    ("labour_market", re.compile(r"^(?:(?:überraschender|unerwarteter)\s+stellenabbau:\s*)?(?:usa|deutschland|eurozone)\s+verlieren\s+[\d.,]+\s+(?:jobs|arbeitsplätze)\b|^(?:us[- ]arbeitsmarkt|deutscher arbeitsmarkt|arbeitsmarkt der eurozone)\s+(?:schrumpft|schwächelt|stagniert)\b|^(?:us|uk|eurozone|german)\s+(?:employment|payrolls)\s+(?:falls?|declines?|shrinks?)\b",re.I)),
    ("inflation", re.compile(r"^(?:inflation (?:in (?:den usa|deutschland|der eurozone))?|(?:us|uk|eurozone|german) inflation)\s+(?:steigt|beschleunigt sich|rises|accelerates)\b",re.I)),
    ("interest_rates", re.compile(r"^(?:fed|ezb|ecb|bank of england)\s+(?:erhöht\s+(?:die |den )?(?:leitzins|zinsen)|raises\s+(?:its\s+)?(?:interest rates|policy rate))\b",re.I)),
    ("economic_growth", re.compile(r"^(?:us[- ]wirtschaft|deutsche wirtschaft|wirtschaft der eurozone|(?:us|uk|german|eurozone) economy)\s+(?:schrumpft|stagniert|contracts|shrinks|stagnates)\b",re.I)),
]

def classify_relationship(title):
    result={"relationship":"unclear","subject":None,"actor":None,"reason":"no_explicit_relationship"}
    if not isinstance(title,str):
        return dict(result,reason="invalid_title")
    core=FOLLOWUP.sub('',title)
    if UNCERTAIN.search(core) or QUALIFIER.search(core):
        return dict(result,reason="uncertainty_or_negation")
    for topic,pattern in MACRO_RULES:
        if pattern.match(core):
            return dict(result,relationship="macro",reason="explicit_macro_scope",macro_topic=topic)
    m=INDIRECT.match(title) or EXTRA_INDIRECT.match(title)
    if m:
        subject,actor=(m.group(k).strip() for k in ("subject","actor"))
        if subject.casefold()!=actor.casefold() and valid_name(subject) and valid_name(actor):
            return dict(relationship="indirect",subject=subject,actor=actor,reason="explicit_third_party_event")
        return dict(result,reason="ambiguous_third_party_names")
    m=DIRECT.match(title) or EXTRA_DIRECT.match(title) or REPORT_DIRECT.match(core)
    if m:
        subject=m.group("subject").strip()
        if valid_name(subject):
            return dict(relationship="direct",subject=subject,actor=subject,reason="explicit_event_subject")
        return dict(result,reason="ambiguous_subject")
    if SECTOR.match(title):
        return dict(relationship="sector",subject=None,actor=None,reason="explicit_sector_scope")
    return result


ANALYST_ACTIONS = [
    ("downgrade", r"\b(?:rating downgrade|analysten[- ]downgrade|analystenabstufung|stuft .{1,80} herab|analyst(?:s)? downgrades? .{1,80})\b"),
    ("upgrade", r"\b(?:rating upgrade|analysten[- ]upgrade|analystenaufstufung|stuft .{1,80} herauf|analyst(?:s)? upgrades? .{1,80})\b"),
    ("target_down", r"\b(?:kursziel\s+(?:sinkt|gesenkt)|senkt (?:das )?kursziel|(?:cuts?|lowers?) (?:the )?price target|price target (?:cut|lowered))\b"),
    ("target_up", r"\b(?:kursziel\s+(?:steigt|erhöht)|erhöht (?:das )?kursziel|raises? (?:the )?price target|price target raised)\b"),
    ("buy", r"\b(?:kaufempfehlung|buy rating|buy recommendation)\b"),
    ("hold", r"\b(?:halteempfehlung|hold rating|hold recommendation)\b"),
    ("sell", r"\b(?:verkaufsempfehlung|sell rating|sell recommendation)\b"),
]

def analyst_details(title):
    if not isinstance(title,str):
        return {"analyst_actions":[],"analyst_status":"none"}
    core=re.sub(r"\s+[–—-]\s+zu recht\?\s*(?: - [^?]+)?$", "", title, flags=re.I)
    actions=[key for key,pattern in ANALYST_ACTIONS if re.search(pattern,core,re.I)]
    if not actions:
        return {"analyst_actions":[],"analyst_status":"context_only" if ANALYST.search(title) else "none"}
    if UNCERTAIN.search(core) or QUALIFIER.search(core):
        return {"analyst_actions":[],"analyst_status":"uncertain"}
    return {"analyst_actions":actions,"analyst_status":"headline_hint"}

def annotate(data):
    items=[dict(row,**classify_relationship(row.get("title")),source_hint=source_hint(row.get("title")),**analyst_details(row.get("title"))) for row in data["items"]]
    for row in items:
        if row["analyst_status"] != "none":
            row["source_hint"]="analyst_context"
    counts=Counter(x["relationship"] for x in items)
    return {"status":"experimental_headline_subject_only","counts":dict(counts),"items":items}

def identity_index(directory, xetra, curated):
    index={}
    def add(name,key):
        if isinstance(name,str) and name.strip():
            index.setdefault(name.casefold().strip(),set()).add(key)
    for name,key,aliases in curated:
        for alias in (name,*aliases): add(alias,key)
    for row in directory:
        name=row.get("title")
        ticker=row.get("ticker")
        if isinstance(name,str) and isinstance(ticker,str) and ticker.strip():
            add(name,ticker.strip().upper())
    for row in xetra:
        if row.get("isin"): add(row.get("name"),"ISIN:"+row["isin"])
    # Explicit reviewed aliases tied to an ISIN, not inferred single-word names.
    # Preserve any competing directory matches instead of overriding them.
    reviewed = [("DE000RENK730", ("RENK", "RENK Group", "RENK Group AG"))]
    for isin, aliases in reviewed:
        key = "ISIN:" + isin
        for alias in aliases:
            add(alias, key)
    return index

def verify_relationship(row,index):
    out=dict(row)
    if row["relationship"] not in ("direct","indirect"):
        return dict(out,identity_status="not_applicable")
    ids=[]
    for field in ("subject","actor"):
        name=row.get(field)
        matches=index.get(name.casefold().strip(),set()) if isinstance(name,str) else set()
        if len(matches)!=1:
            return dict(out,identity_status="ambiguous" if matches else "unmatched",
                        relationship="unclear",reason="identity_not_unique",
                        extracted_subject=row.get("subject"),extracted_actor=row.get("actor"),
                        subject=None,actor=None)
        ids.append(next(iter(matches)))
    if row["relationship"]=="indirect" and ids[0]==ids[1]:
        return dict(out,identity_status="ambiguous",relationship="unclear",reason="same_issuer",
                    subject=None,actor=None)
    return dict(out,identity_status="directory_match",subject_id=ids[0],actor_id=ids[1])


TARGET_LABEL = r"\b(?:price target|kursziel)\b"
TARGET_AMOUNT = r"\d+(?:[.,]\d{1,2})?"
TARGET_CURRENCY = r"(?:US\$|\$|€|£|(?:USD|EUR|Euro|GBP)\b)"
EXPLICIT_TARGET = re.compile(
    TARGET_LABEL
    + r"\s*(?:(?:raised|lowered|cut|set|gesenkt|erhöht|sinkt|steigt)\s+)?"
    + r"(?:(?:to|at|auf|bei)\s+|:\s*)?"
    + rf"(?:(?P<prefix>{TARGET_CURRENCY})\s*(?P<prefix_amount>{TARGET_AMOUNT})"
    + rf"|(?P<suffix_amount>{TARGET_AMOUNT})\s*(?P<suffix>{TARGET_CURRENCY}))"
    + rf"(?![\w%$€£]|[.,]\d|\s*(?:[-–—/,]\s*|(?:to|bis|and|und)\s+)(?:\d|{TARGET_CURRENCY})"
    + rf"|\s*(?:%|{TARGET_CURRENCY}|(?:CAD|AUD|NZD|HKD|million|billion|Mio|Mrd)\b))",
    re.I,
)
TARGET_CURRENCIES = {
    "$": "USD", "us$": "USD", "usd": "USD",
    "€": "EUR", "eur": "EUR", "euro": "EUR",
    "£": "GBP", "gbp": "GBP",
}


def explicit_price_target(title):
    """Extract one directly stated target with an unambiguous amount."""
    if len(re.findall(TARGET_LABEL, title, re.I)) != 1:
        return None
    match = EXPLICIT_TARGET.search(title)
    if match is None:
        return None
    currency = match.group("prefix") or match.group("suffix")
    amount = match.group("prefix_amount") or match.group("suffix_amount")
    value = Decimal(amount.replace(",", "."))
    value_text = format(value, "f")
    if "." in value_text:
        value_text = value_text.rstrip("0").rstrip(".")
    return {"quantity": "price_target", "currency": TARGET_CURRENCIES[currency.casefold()],
            "value": value_text}


# A specific reporting period or an amended filing needs more evidence to link.
REPORT_SPECIFIER = re.compile(
    r"\b(?:10-q\s*/\s*a|20\d{2}|q[1-4]|[1-4]q|"
    r"[1-4]\.?\s*quartal|(?:first|second|third|fourth)[ -]quarter|"
    r"(?:erst(?:e[snmr]?)?|zweit(?:e[snmr]?)?|dritt(?:e[snmr]?)?|viert(?:e[snmr]?)?)\s+quartal)\b",
    re.I,
)


def headline_event(core):
    match = REPORT_DIRECT.match(FOLLOWUP.sub("", core))
    if match and match.group("quarterly_report_delay") and not REPORT_SPECIFIER.search(core):
        return "quarterly_report_delay"
    return None


# The editor-confirmed source articles from the December 2026 Nvidia filing delay.
REVIEWED_NVIDIA_ARTICLES = (
    ("aktien.news", "2026-12-05T09:12:14+00:00",
     "Nvidia verschiebt Quartalsbericht: 40 Prozent unter dem Rekordhoch - aktien.news",
     "https://www.aktien.news/videos/nvidia-verschiebt-quartalsbericht-40-prozent-unter-dem-rekordhoch"),
    ("Yahoo Finance", "2026-12-04T23:29:19+00:00",
     "Nvidia delays 10-Q report after revealing a breakdown in internal safeguards. What else don't investors know? - Yahoo Finance",
     "https://uk.finance.yahoo.com/news/nvidia-delays-10-q-report-after-revealing-a-breakdown-in-internal-safeguards-what-else-dont-investors-know-232919684.html/"),
    ("CNBC", "2026-12-04T21:50:39+00:00",
     "Nvidia delays 10-Q report, investigates ex-sales chief for relationship with customer - CNBC",
     "https://www.cnbc.com/2026/12/04/nvidia-says-quarterly-earnings-filing-will-be-delayed.html"),
    ("Reuters", "2026-12-04T14:19:00+00:00",
     "Nvidia delays 10-Q, admits management failings as scrutiny over Huang mounts - Reuters",
     "https://www.investing.com/news/stock-market-news/nvidia-delays-10-q-admits-management-failings-as-scrutiny-over-huang-mounts-5067539"),
)


def confirmed_reporting_events(articles, pairs):
    """Summarize the manually verified Nvidia event when all six links are present."""
    feed_urls = {}
    for article in articles:
        if article["reason"] == "eligible" and article["issuer_id"] == "NVDA":
            key = (article["title"], article["date"])
            feed_urls.setdefault(key, set()).add(article["url"])

    sources = []
    for publisher, date, title, original_url in REVIEWED_NVIDIA_ARTICLES:
        urls = feed_urls.get((title, date), set())
        if len(urls) != 1:
            return []
        sources.append(dict(publisher=publisher, published_at=date, title=title,
                            url=original_url, feed_url=next(iter(urls))))

    expected_pairs = {frozenset(urls) for urls in combinations(
        (source["feed_url"] for source in sources), 2
    )}
    observed_pairs = {frozenset(pair["urls"]) for pair in pairs
                      if pair["issuer_id"] == "NVDA"
                      and pair.get("headline_event") == "quarterly_report_delay"}
    if len(expected_pairs) != 6 or not expected_pairs <= observed_pairs:
        return []

    return [dict(event_id="NVDA-10Q-2026-10-25", issuer_id="NVDA",
                 headline_event="quarterly_report_delay", status="manually_confirmed",
                 announced_on="2026-12-04", report_period_end="2026-10-25",
                 sec_notice_url="https://www.sec.gov/Archives/edgar/data/1045810/000104581026000095/q3fy27nt10-q.htm",
                 source_count=len(sources), pair_count=len(expected_pairs), sources=sources)]


# Bind the date to the filing period, never to the publication date or deadline.
DATED_QUARTERLY_DELAY = re.compile(
    r"^(?P<issuer>[\w][\w.,& -]{0,80}?)\s+(?:"
    r"delays?\s+(?:filing\s+of\s+)?(?:(?:its|the)\s+)?(?:quarterly\s+)?"
    r"(?:report\s+on\s+(?:form\s+)?|(?:form\s+)?)10-q(?:\s+(?:report|filing))?"
    r"\s+for\s+(?:the\s+)?(?:quarterly\s+period|period|quarter|three months)\s+end(?:ed|ing)\s+"
    r"|verschiebt\s+(?:den\s+|seinen\s+)?"
    r"(?:10-q(?:-quartalsbericht|-bericht)?|quartalsbericht\s+\((?:form\s+)?10-q\))"
    r"\s+für\s+das\s+quartal\s+zum\s+)",
    re.I,
)
PERIOD_DATE = re.compile(
    r"(?:(?P<iso>\d{4}-\d{2}-\d{2})|"
    r"(?P<month_en>[a-z]+)\s+(?P<day_en>\d{1,2}),\s*(?P<year_en>\d{4})|"
    r"(?P<day_de>\d{1,2})\.\s*(?P<month_de>[a-zä]+)\s+(?P<year_de>\d{4}))"
    r"(?=$|[.,:;]\s|[.!]$)",
    re.I,
)
MONTHS = {
    name: number
    for number, names in enumerate(
        ("january januar", "february februar", "march märz", "april", "may mai",
         "june juni", "july juli", "august", "september", "october oktober",
         "november", "december dezember"), start=1,
    )
    for name in names.split()
}


def period_end(text):
    match = PERIOD_DATE.match(text)
    if not match:
        return None
    # A second period or a date range leaves the scoped filing unclear.
    if re.search(r"\b(?:period|quarter|months)\s+end(?:ed|ing)\b|\bquartal\s+zum\b"
                 r"|^\s*[-–—]\s*\d|^[,;]\s*(?:and|or|und|oder|\d)", text[match.end():], re.I):
        return None
    try:
        if match["iso"]:
            return date.fromisoformat(match["iso"])
        month = MONTHS[(match["month_en"] or match["month_de"]).casefold()]
        return date(int(match["year_en"] or match["year_de"]), month,
                    int(match["day_en"] or match["day_de"]))
    except (KeyError, ValueError):
        return None


def quarterly_reporting_groups(rows, index):
    """Report multi-source 10-Q delays with an explicit, identical period end."""
    grouped = {}
    reasons = Counter()
    for row in rows:
        title, source, url = (row.get(key) for key in ("title", "source", "url"))
        if not isinstance(title, str):
            continue
        core = title.removesuffix(" - " + source) if isinstance(source, str) and source else title
        core = FOLLOWUP.sub("", core)
        match = DATED_QUARTERLY_DELAY.match(core)
        if not match or UNCERTAIN.search(core) or QUALIFIER.search(core):
            continue
        issuer = index.get(match["issuer"].casefold(), set())
        if len(issuer) != 1:
            reasons["identity_not_unique"] += 1
            continue
        period = period_end(core[match.end():])
        if period is None:
            reasons["missing_or_ambiguous_period"] += 1
            continue
        try:
            published = datetime.fromisoformat(row["date"].replace("Z", "+00:00"))
        except (KeyError, ValueError, TypeError, AttributeError):
            reasons["invalid_source_metadata"] += 1
            continue
        if (published.tzinfo is None or published.date() < period or not isinstance(source, str)
                or not source.strip() or not isinstance(url, str) or not url.startswith("https://")):
            reasons["invalid_source_metadata"] += 1
            continue
        grouped.setdefault((next(iter(issuer)), period), []).append((published, source, url, title))

    result = []
    for (issuer, period), reports in sorted(grouped.items()):
        sources = []
        publishers, urls = set(), set()
        for published, publisher, url, title in sorted(reports):
            name = publisher.strip().casefold()
            if name in publishers or url in urls:
                continue
            publishers.add(name)
            urls.add(url)
            sources.append((published, dict(publisher=publisher, published_at=published.isoformat(),
                                            title=title, url=url)))
        if len(sources) < 2:
            reasons["single_source"] += 1
            continue
        if sources[-1][0] - sources[0][0] > timedelta(hours=48):
            reasons["group_date_span"] += 1
            continue
        result.append(dict(
            event_id=f"{issuer}-10Q-{period.isoformat()}", issuer_id=issuer,
            headline_event="quarterly_report_delay", filing_form="10-Q",
            report_period_end=period.isoformat(), status="review_only",
            evidence="same_issuer_form_and_explicit_period_end",
            source_count=len(sources), pair_count=len(sources) * (len(sources) - 1) // 2,
            sources=[source for _, source in sources],
        ))
    return result, dict(reasons)


def possible_event_pairs(rows,index):
    """Review links only; no transitive merge or scoring changes."""
    from difflib import SequenceMatcher
    article_review=[]
    pair_reasons=Counter()
    pair_review=[]
    def candidate(row):
        def reject(reason,**details):
            article_review.append(dict(title=row.get('title'),url=row.get('url'),reason=reason,**details))
            return None
        title=row.get("title","")
        source=row.get("source","")
        if not isinstance(title,str) or not isinstance(source,str):
            return reject('invalid_title_or_source')
        if source and title.endswith(" - "+source):
            title=title[:-len(source)-3]
        core=re.sub(r"\s+[–—-]\s+zu recht\?$","",title,flags=re.I)
        # Only explicit leading issuer or issuer following a narrow target prefix.
        namepart=re.sub(r"^kursziel gesenkt:\s*","",core,flags=re.I)
        ids=set()
        names=[]
        if row.get("identity_status")=="directory_match" and row.get("relationship")=="direct":
            ids.add(row["subject_id"])
        elif row.get("analyst_status")=="headline_hint":
            for m in re.finditer(r"[- ]aktie\b|:",namepart,re.I):
                name=namepart[:m.start()].strip().casefold()
                names.append(name)
                ids.update(index.get(name,set()))
        if len(ids)!=1:
            return reject('identity_ambiguous' if ids else 'identity_missing',names=names,matched_ids=sorted(ids))
        actions=set(row.get("analyst_actions",[]))
        if row.get("analyst_status")=="headline_hint" and actions:
            kind="analyst"
            topics=actions
        elif row.get("relationship")=="direct":
            kind="direct"
            topics=set(row.get("categories",[]))
        else:
            return reject('unsupported_event')
        try:
            date=datetime.fromisoformat(row["date"].replace("Z","+00:00"))
            if date.tzinfo is None: return reject('missing_timezone')
        except (KeyError,ValueError,TypeError,AttributeError):
            return reject('invalid_feed_date')
        url=row.get("url")
        if not isinstance(url,str) or not url.startswith("https://"): return reject("invalid_url")
        normalized=" ".join(re.findall(r"\w+",core.casefold()))
        target=explicit_price_target(core)
        event=headline_event(core) if kind=="direct" else None
        article_review.append(dict(title=row.get('title'),url=url,reason='eligible',issuer_id=next(iter(ids)),kind=kind,topics=sorted(topics),date=date.isoformat(),price_target=target,headline_event=event))
        return (next(iter(ids)),kind,topics,date,url,normalized,target,event)
    candidates=[c for row in rows if (c:=candidate(row)) is not None]
    pairs=[]
    for i,a in enumerate(candidates):
        for b in candidates[i+1:]:
            def reject_pair(reason,**details):
                pair_reasons[reason]+=1
                if len(pair_review)<100 and a[0]==b[0]:
                    pair_review.append(dict(urls=[a[4],b[4]],issuer_id=a[0],reason=reason,**details))
            if a[0]!=b[0]: reject_pair('different_issuer'); continue
            if a[1]!=b[1]: reject_pair('different_kind'); continue
            if a[4]==b[4]: reject_pair('same_url'); continue
            if not a[2]&b[2]: reject_pair('no_shared_topic'); continue
            if abs((a[3]-b[3]).total_seconds())>48*3600: reject_pair('date_gap',hours=round(abs((a[3]-b[3]).total_seconds())/3600,2)); continue
            left_target, right_target = a[6], b[6]
            number_comparison = "missing_explicit_target"
            if left_target and right_target:
                if left_target["currency"] != right_target["currency"]:
                    number_comparison = "different_currencies"
                elif left_target["value"] != right_target["value"]:
                    reject_pair("conflicting_numbers", price_targets=[left_target, right_target])
                    continue
                else:
                    number_comparison = "matching_targets"
            if a[1]=="analyst" and any({x,y}<=a[2]|b[2] for x,y in [("upgrade","downgrade"),("target_up","target_down"),("buy","sell")]): reject_pair("conflicting_actions"); continue
            headline_similarity = SequenceMatcher(None, a[5], b[5]).ratio()
            same_event_statement = a[7] is not None and a[7] == b[7]
            similarity = 1.0 if same_event_statement else headline_similarity
            comparison = {
                "similarity": round(similarity, 3),
                "similarity_method": "explicit_event" if same_event_statement else "headline_text",
                "number_comparison": number_comparison,
            }
            if similarity < 0.65:
                reject_pair("low_similarity", **comparison)
                continue
            if same_event_statement:
                comparison.update(headline_event=a[7], headline_similarity=round(headline_similarity, 3))
            pairs.append(dict(issuer_id=a[0], kind=a[1], shared_topics=sorted(a[2] & b[2]),
                              urls=[a[4], b[4]], status="possible_same_event", **comparison))
    return {"status":"review_only","eligible_articles":len(candidates),"pairs":pairs,"confirmed_events":confirmed_reporting_events(article_review,pairs),"article_reasons":dict(Counter(x["reason"] for x in article_review)),"article_review":article_review[:100],"pair_reasons":dict(pair_reasons),"pair_review":pair_review}

def review_with_directory(data,directory,xetra,curated):
    result=annotate(data)
    index=identity_index(directory,xetra,curated)
    result["items"]=[verify_relationship(row,index) for row in result["items"]]
    result["counts"]=dict(Counter(row["relationship"] for row in result["items"]))
    result["status"]="experimental_directory_match"
    result["updated"]=data.get("updated")
    result["event_review"]=possible_event_pairs(result["items"],index)
    groups, group_reasons = quarterly_reporting_groups(result["items"], index)
    result["event_review"].update(reporting_groups=groups, reporting_group_reasons=group_reasons)
    print("Risk event review: "+json.dumps({"eligible_articles":result["event_review"]["eligible_articles"],"possible_pairs":len(result["event_review"]["pairs"])}))
    for key in ("article_reasons","pair_reasons"):
        print("Risk event "+key+": "+json.dumps(result["event_review"][key]))
    for key in ("article_review","pair_review"):
        for entry in result["event_review"][key]:
            print("Risk event "+key+": "+json.dumps(entry,ensure_ascii=True))
    for pair in result["event_review"]["pairs"][:100]:
        print("Risk event pair: "+json.dumps(pair,ensure_ascii=True))
    for event in result["event_review"]["confirmed_events"]:
        print("Risk event confirmed: "+json.dumps(event,ensure_ascii=True))
    print("Risk reporting group reasons: "+json.dumps(group_reasons))
    for group in groups:
        print("Risk reporting group: "+json.dumps(group,ensure_ascii=True))
    print("Risk identity coverage: "+json.dumps(dict(Counter(row["identity_status"] for row in result["items"]))))
    print("Risk identity relationships: "+json.dumps(result["counts"]))
    for row in result["items"][:100]:
        print("Risk identity review: "+json.dumps({k:row.get(k) for k in ("title","relationship","identity_status","subject_id","actor_id","extracted_subject","reason","macro_topic","analyst_status","analyst_actions")},ensure_ascii=True))
    Path("risk_identity_shadow.json").write_text(json.dumps(result,ensure_ascii=False),encoding="utf-8")
    return result

if __name__=="__main__":
    result=annotate(json.loads(Path("risk.json").read_text(encoding="utf-8")))
    Path("risk_relationship_shadow.json").write_text(json.dumps(result,ensure_ascii=False),encoding="utf-8")
    print("Risk relationship shadow: "+json.dumps(result["counts"]))
    print("Risk analyst coverage: "+json.dumps(dict(Counter(x["analyst_status"] for x in result["items"]))))
    print("Risk relationship reasons: "+json.dumps(dict(Counter(x["reason"] for x in result["items"]))))
    for row in result["items"][:100]:
        fields={k:row.get(k) for k in ("title","categories","relationship","subject","actor","source_hint","reason","macro_topic")}
        print("Risk relationship review: "+json.dumps(fields,ensure_ascii=True))
    print("Risk relationship review coverage: "+str(min(100,len(result["items"])))+"/"+str(len(result["items"])))
