"""Shadow comparison of headline risk hints, with no production-score changes."""
import json
import re
from collections import Counter
from pathlib import Path
from risk import RULES, RANK, LOCAL_NEGATION, RESOLVED, NEGATION, SPECULATIVE, classify

EXTRA_RULES = [
    ("high", "Prognosesenkung", r"\b(?:prognose (?:gesenkt|nach unten korrigiert)|kürzt (?:die |seine )?(?:jahres|gewinn|umsatz|ergebnis)prognose|(?:cuts?|lowers?|reduces?) (?:its |the )?(?:full[- ]year |annual )?(?:outlook|guidance)|withdraws? (?:its )?(?:full[- ]year )?guidance|zieht (?:die |seine )?prognose zurück)\b"),
    ("medium", "Auftragsverlust", r"\b(?:loses? (?:a |an |its |the )?(?:major |key |government )?contract|(?:major |government )?contract (?:is |was )?(?:cancelled|canceled|terminated)|(?:cancels?|terminates?) (?:a |its |the )?(?:major |government )?contract|auftrag (?:wurde )?storniert)\b"),
    ("medium", "Kapitalverwässerung", r"\b(?:verwässert (?:die |den )?(?:bestehenden )?(?:anteile|aktien|aktionäre)|(?:aktienemission|kapitalerhöhung) mit (?:einem )?(?:preis)?abschlag|(?:discounted|below[- ]market) (?:equity|share|stock) offering|(?:equity|share|stock) offering (?:priced )?at (?:a |an )?discount|dilutes? existing (?:shareholders|holdings))\b"),
    ("medium", "Produktrückruf", r"\b(?:startet (?:einen )?produktrückruf|ruft (?:seine |eigene )?produkte zurück|(?:issues|announces|initiates) (?:a )?(?:product|vehicle|food) recall|produktrückruf (?:gestartet|angekündigt))\b"),
    ("low", "Dividendenkürzung", r"\b(?:dividendenkürzung|kürzt (?:die |seine )?dividende|setzt (?:die |seine )?dividende aus|(?:cuts?|suspends?|eliminates?) (?:its |the )?dividend|dividend (?:cut|suspended))\b"),
]
MORE_UNCERTAIN = re.compile(r"\b(?:expects?|expected|erwartet|befürchtet|fears?|would|if|falls|spekulation(?:en)?|unbestätigt|unconfirmed|allegedly|possible|potential|mögliche[rsnm]?|geplant|plant|plans?|considering|considers?|erwägt|prüft|angeblich)\b",re.I)
FOLLOWUP = re.compile(r"[.:]\s+(?:what went wrong|what else (?:do|don't) investors know|was ist passiert|was bedeutet das)\?\s*$",re.I)
MORE_NEGATED_LEFT = re.compile(r"\b(?:denies?|rules? out|dementiert|verneint)\s+(?:[\w-]+\s+){0,3}$",re.I)
MORE_RESOLVED_RIGHT = re.compile(r"^\s+(?:(?:was|were|has been|wurde|ist|konnte)\s+)?(?:resolved|averted|denied|dementiert|behoben|abgewendet|verhindert|ausgeschlossen)\b",re.I)
ANALYST_FOLLOWUP = re.compile(r"\s+[–—-]\s+zu recht\?\s*$",re.I)
EXPLICIT_DOWNGRADE = re.compile(r"\b(?:nach (?:einem )?analysten[- ]downgrade|after (?:a |an )?(?:rare |double |rare double )?downgrade(?: to (?:sell|hold|underperform|neutral))?|(?:analyst|broker) downgrades?|stuft .{1,80} herab)\b",re.I)
ANALYST_CONTEXT = re.compile(r"\b(?:analyst(?:en|s)?|kursziel|price target|broker rating)\b",re.I)

def core_title(title, source=None):
    if isinstance(source,str) and source and title.endswith(" - "+source):
        title=title[:-(len(source)+3)]
    return FOLLOWUP.sub("",title).strip()

def classify_shadow(title,source=None):
    if not isinstance(title,str):
        return [],"invalid_title"
    core=core_title(title,source)
    # Detach only a narrow rhetorical follow-up to an explicit analyst action.
    analyst_downgrade=bool(EXPLICIT_DOWNGRADE.search(core))
    if analyst_downgrade:
        core=ANALYST_FOLLOWUP.sub("",core)
    # English "falls after a downgrade" is an observed price move, not the
    # German conditional conjunction "falls". Apply this exception only here.
    uncertainty_core=re.sub(r"\bfalls\s+after\b","after",core,flags=re.I) if analyst_downgrade else core
    if "?" in core or SPECULATIVE.search(uncertainty_core) or MORE_UNCERTAIN.search(uncertainty_core):
        return [],"uncertain_or_question"
    hits={}
    for level,category,pattern in RULES+EXTRA_RULES:
        for match in re.finditer(pattern,core,re.I):
            left=core[:match.start()]
            right=core[match.end():]
            # Limit negation to the immediate event, not to an unrelated clause.
            if NEGATION.search(match.group()) or LOCAL_NEGATION.search(left) or MORE_NEGATED_LEFT.search(left) or RESOLVED.search(right) or MORE_RESOLVED_RIGHT.search(right):
                continue
            # Analyst commentary can remain an analyst hint; it is not evidence
            # that the issuer has actually made a corporate announcement.
            if ANALYST_CONTEXT.search(core) and category!="Analystenabstufung":
                continue
            prior=hits.get(category)
            if prior is None or RANK[level]>RANK[prior["level"]]:
                hits[category]={"level":level,"category":category,"matched_text":match.group()}
            break
    return sorted(hits.values(),key=lambda x:-RANK[x["level"]]),"rule_match" if hits else "no_unambiguous_rule"

def compare(data):
    counters=Counter()
    added=Counter()
    removed=Counter()
    reasons=Counter()
    seen=set()
    samples={}
    sample_keys=set()
    for item in data.get("items",[]):
        title,url=item.get("title"),item.get("url")
        if not isinstance(title,str) or not isinstance(url,str) or not url.startswith("https://") or url in seen:
            continue
        seen.add(url)
        old=classify(title)
        new,reason=classify_shadow(title,item.get("source"))
        counters["headlines"]+=1
        counters["old_hints"]+=bool(old)
        counters["shadow_hints"]+=bool(new)
        if new and not old:
            counters["new_only"]+=1
        if old and not new:
            counters["old_only"]+=1
            reasons[reason]+=1
        old_categories={x["category"] for x in old}
        new_categories={x["category"] for x in new}
        if old_categories!=new_categories:
            counters["changed_categories"]+=1
        added.update(new_categories-old_categories)
        removed.update(old_categories-new_categories)
        priority_changed=bool(old and new and old[0]["level"]!=new[0]["level"])
        if priority_changed:
            counters["changed_priority"]+=1
        if old_categories!=new_categories or priority_changed:
            group="new_only" if new and not old else "old_only" if old and not new else "changed"
            bucket=samples.setdefault(group,[])
            key=(group," ".join(title.casefold().split()),tuple(sorted(old_categories)),tuple(sorted(new_categories)))
            if len(bucket)<30 and key not in sample_keys:
                sample_keys.add(key)
                bucket.append({"group":group,"title":" ".join(title.split())[:500],
                    "source":str(item.get("source") or "")[:150],"url":url[:2000],
                    "legacy":old,"shadow":new,"reason":reason})
    return {"status":"shadow_only","counts":dict(counters),
            "added_categories":dict(added),"removed_categories":dict(removed),
            "old_only_reasons":dict(reasons),"review_samples":[x for group in sorted(samples) for x in samples[group]]}

def self_test():
    cases=[
        ("Example cuts full-year guidance","Prognosesenkung"),
        ("Example verliert einen Großauftrag","Auftragsverlust"),
        ("Example government contract terminated","Auftragsverlust"),
        ("Example Kapitalerhöhung mit Abschlag","Kapitalverwässerung"),
        ("Example announces a product recall","Produktrückruf"),
        ("Example suspends its dividend","Dividendenkürzung"),
        ("Example meldet keine Gewinnwarnung, aber Produktionsstopp","Produktionsstopp"),
        ("Example delays its 10-Q. What happened?",None),
        ("Example delays its 10-Q. What else don't investors know?","Berichtsverzögerung"),
        ("Kapitalerhöhung bei Example",None),
        ("Example plant Kapitalerhöhung mit Abschlag",None),
        ("Droht Example die Insolvenz?",None),
        ("Example Gewinnwarnung wurde dementiert",None),
        ("Example denies accounting fraud",None),
        ("Analyst erwartet Example Gewinnwarnung",None),
        ("Analyst senkt Kursziel wegen Lieferengpässen",None),
        ("Example Aktie fällt um 8 Prozent",None),
        ("Example stock falls after rare double downgrade to sell at Broker","Analystenabstufung"),
        ("Example Aktie gibt nach Analysten-Downgrade nach – zu Recht?","Analystenabstufung"),
        ("Example könnte nach Analysten-Downgrade fallen – zu Recht?",None),
        ("Example Aktie: Analysten-Downgrade?",None),
        ("Example Gewinnwarnung - Kursziel sinkt - Aktienanalyse",None),
    ]
    for title,expected in cases:
        hits,_=classify_shadow(title)
        assert (hits[0]["category"] if hits else None)==expected,(title,hits)
    assert classify_shadow("Example heute - Gewinnwarnung Portal","Gewinnwarnung Portal")[0]==[]
    item={"title":"Example cuts full-year guidance","url":"https://example.com/a"}
    result=compare({"items":[item,item]})
    assert result["counts"]["headlines"]==1 and result["counts"]["new_only"]==1
    assert len(result["review_samples"])==1 and result["review_samples"][0]["group"]=="new_only"
    many=compare({"items":[{"title":f"Example {i} cuts full-year guidance","url":f"https://example.com/{i}"} for i in range(40)]})
    assert len(many["review_samples"])==30 and many["counts"]["new_only"]==40
    print("Risk event shadow tests passed")

if __name__=="__main__":
    import sys
    if "--self-test" in sys.argv:
        self_test()
    else:
        source=Path("history/news.json" if Path("history/news.json").exists() else "news.json")
        result=compare(json.loads(source.read_text(encoding="utf-8")))
        samples=result.pop("review_samples")
        print("Risk event shadow: "+json.dumps(result,sort_keys=True,ensure_ascii=False))
        for sample in samples:
            print("Risk event review sample: "+json.dumps(sample,ensure_ascii=True))
