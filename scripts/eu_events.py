"""Conservative German headline classification; research hints, not verified events."""
import re
import unicodedata

RULES=[
("major_order","chance",r"\b(?:erhält|gewinnt|sichert sich|meldet|erteilt)\b.{0,65}\b(?:neuen\s+)?(?:großauftrag|grossauftrag|kundenauftrag|millionenauftrag)\b|\bgroßauftrag\b.{0,40}\b(?:erhalten|gewonnen)\b"),
("guidance_up","chance",r"\b(?:hebt|erhöht)\b.{0,60}\b(?:prognose|jahresprognose|gewinnprognose|umsatzprognose|ergebnisprognose)\b|\b(?:prognose|jahresprognose)\b.{0,35}\b(?:angehoben|erhöht)\b"),
("revenue_growth","chance",r"\b(?:umsatzwachstum|umsatzsteigerung)\b|\b(?:umsatz|umsätze)\b.{0,35}\b(?:steigt|steigen|gestiegen|wächst|gewachsen)\b|\bsteigert\b.{0,30}\b(?:umsatz|umsätze)\b"),
("profit_growth","chance",r"\b(?:gewinnwachstum|gewinnsteigerung)\b|\b(?:gewinn|jahresüberschuss|betriebsergebnis)\b.{0,35}\b(?:steigt|gestiegen|wächst|gewachsen)\b|\bsteigert\b.{0,30}\b(?:gewinn|jahresüberschuss)\b"),
("partnership","chance",r"\b(?:schließt|vereinbart|startet|gründet)\b.{0,50}\bstrategische\s+(?:partnerschaft|kooperation)\b"),
("profit_warning","risk",r"\bgewinnwarnung\b"),
("guidance_down","risk",r"\b(?:senkt|reduziert|korrigiert)\b.{0,60}\b(?:prognose|jahresprognose|gewinnprognose|umsatzprognose|ergebnisprognose)\b|\b(?:prognose|jahresprognose)\b.{0,35}\b(?:gesenkt|reduziert)\b"),
("order_cancelled","risk",r"\b(?:auftragsstornierung|vertragskündigung)\b|\b(?:storniert|kündigt)\b.{0,50}\b(?:auftrag|großauftrag|kundenauftrag|vertrag)\b|\b(?:auftrag|großauftrag|kundenauftrag)\b.{0,30}\b(?:storniert|gekündigt)\b"),
("insolvency","risk",r"\b(?:insolvenzantrag|insolvenzverfahren|zahlungsunfähigkeit)\b|\bmeldet\b.{0,30}\binsolvenz\b"),
("capital_increase","context",r"\bkapitalerhöhung\b"),
("buyback","context",r"\b(?:aktienrückkauf|aktienrückkaufprogramm)\b"),
("merger","context",r"\b(?:fusion|übernahmeangebot|unternehmensübernahme|akquisition)\b|\bübernimmt\b"),
("financing","context",r"\b(?:finanzierung|refinanzierung|kreditvereinbarung|anleiheemission)\b"),
]
UNCERTAIN=r"\b(?:kein(?:e|en|er|es|em)?|nicht|weder|dementiert|dementi|bestreitet|gerücht(?:e|en)?|spekulation(?:en)?|möglich(?:e|er|es|en)?|könnte(?:n)?|plant|geplant|prüft|erwägt|beabsichtigt|erwartet|erhofft|strebt|will|soll|falls|sofern|unbestätigt|absichtserklärung|unverbindlich(?:e|er|es|en)?|abgelehnt|gescheitert|ausgeschlossen|zurückgezogen|vermeidet|droht)\b"
PRIOR=r"\b(?:bereits bekannt|wie bereits (?:gemeldet|veröffentlicht|angekündigt)|erneut bestätigt|bestätigt (?:die |ihre )?(?:jahres)?prognose|rückblick|wiederholung|nachtrag|korrektur)\b"
CONTRAST=r"\b(?:aber|jedoch|hingegen|trotz|während|obwohl|zugleich)\b"
NEGATIVE=r"\b(?:rückgang|rückläufig|sinkt|gesunken|verlust|verluste|schrumpft|verlangsamt|schwächer|weniger|enttäuscht|verfehlt|storniert|gekündigt|stornierung|auftragsstornierung|vertragskündigung|insolvenz|insolvenzantrag|insolvenzverfahren|gewinnwarnung|senkt|gesenkt|reduziert|reduzierung|stoppt|beendet)\b"

def classify(title,kind):
    text=unicodedata.normalize("NFKC",title).casefold()
    result={"event_category":None,"event_direction":"unknown","event_status":"no_match","event_matches":[]}
    if kind not in {"ad_hoc","corporate_news","takeover"}:
        return dict(result,event_status="unsupported_type")
    matches=[(key,direction) for key,direction,pattern in RULES if re.search(pattern,text)]
    result["event_matches"]=[key for key,_ in matches]
    if not matches:
        return result
    if re.search(PRIOR,text):
        return dict(result,event_status="prior_or_update")
    if re.search(UNCERTAIN,text):
        return dict(result,event_status="uncertain_or_negated")
    if len(matches)!=1 or re.search(CONTRAST,text):
        return dict(result,event_status="ambiguous")
    key,direction=matches[0]
    if direction=="chance" and re.search(NEGATIVE,text):
        return dict(result,event_status="ambiguous")
    return dict(result,event_category=key,event_direction=direction,event_status="headline_hint")
