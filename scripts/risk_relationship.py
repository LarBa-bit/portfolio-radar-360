"""Experimental headline relationship hints, relative to an explicit headline subject."""
import json
import re
from collections import Counter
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


REPORT_DIRECT = re.compile(r"^(?P<subject>"+NAME+r")\s+(?:delays\s+(?:its\s+)?10-q(?:\s+(?:report|filing))?|verschiebt\s+(?:den\s+|seinen\s+)?quartalsbericht|acknowledges\s+[\"“]?material weaknesses in its internal control(?: over financial reporting)?|meldet\s+schwächen\s+in\s+(?:den\s+)?finanzkontrollen)\b",re.I)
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

def review_with_directory(data,directory,xetra,curated):
    result=annotate(data)
    index=identity_index(directory,xetra,curated)
    result["items"]=[verify_relationship(row,index) for row in result["items"]]
    result["counts"]=dict(Counter(row["relationship"] for row in result["items"]))
    result["status"]="experimental_directory_match"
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
