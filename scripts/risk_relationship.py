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

def classify_relationship(title):
    result={"relationship":"unclear","subject":None,"actor":None,"reason":"no_explicit_relationship"}
    if not isinstance(title,str) or UNCERTAIN.search(title):
        return result
    m=INDIRECT.match(title)
    if m:
        subject,actor=(m.group(k).strip() for k in ("subject","actor"))
        if subject.casefold()!=actor.casefold():
            return dict(relationship="indirect",subject=subject,actor=actor,reason="explicit_third_party_warning")
        return result
    m=DIRECT.match(title)
    if m:
        subject=m.group("subject").strip()
        if not re.search(r"\b(?:und|and|oder|or|analyst|analysten)\b",subject,re.I):
            return dict(relationship="direct",subject=subject,actor=subject,reason="explicit_warning_subject")
    if SECTOR.match(title):
        return dict(relationship="sector",subject=None,actor=None,reason="explicit_sector_scope")
    return result

def annotate(data):
    items=[dict(row,**classify_relationship(row.get("title"))) for row in data["items"]]
    counts=Counter(x["relationship"] for x in items)
    return {"status":"experimental_headline_subject_only","counts":dict(counts),"items":items}

if __name__=="__main__":
    result=annotate(json.loads(Path("risk.json").read_text(encoding="utf-8")))
    Path("risk_relationship_shadow.json").write_text(json.dumps(result,ensure_ascii=False),encoding="utf-8")
    print("Risk relationship shadow: "+json.dumps(result["counts"]))
