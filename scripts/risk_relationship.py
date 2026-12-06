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

def classify_relationship(title):
    result={"relationship":"unclear","subject":None,"actor":None,"reason":"no_explicit_relationship"}
    if not isinstance(title,str):
        return dict(result,reason="invalid_title")
    core=FOLLOWUP.sub('',title)
    if UNCERTAIN.search(core) or QUALIFIER.search(core):
        return dict(result,reason="uncertainty_or_negation")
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

def annotate(data):
    items=[dict(row,**classify_relationship(row.get("title")),source_hint=source_hint(row.get("title"))) for row in data["items"]]
    counts=Counter(x["relationship"] for x in items)
    return {"status":"experimental_headline_subject_only","counts":dict(counts),"items":items}

if __name__=="__main__":
    result=annotate(json.loads(Path("risk.json").read_text(encoding="utf-8")))
    Path("risk_relationship_shadow.json").write_text(json.dumps(result,ensure_ascii=False),encoding="utf-8")
    print("Risk relationship shadow: "+json.dumps(result["counts"]))
    print("Risk relationship reasons: "+json.dumps(dict(Counter(x["reason"] for x in result["items"]))))
    for row in result["items"][:100]:
        fields={k:row.get(k) for k in ("title","categories","relationship","subject","actor","source_hint","reason")}
        print("Risk relationship review: "+json.dumps(fields,ensure_ascii=True))
    print("Risk relationship review coverage: "+str(min(100,len(result["items"])))+"/"+str(len(result["items"])))
