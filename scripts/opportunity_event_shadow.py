"""Conservative alternative opportunity headline rules; never used for scoring."""
import re
from collections import Counter

UNCERTAIN_OR_NEGATIVE=re.compile(r"\b(?:kein(?:e|en|em|er|es)?|nicht|ohne|verliert|verloren|storniert|gerüchte?|möglich(?:e[rsnm]?)?|könnte|angeblich|unbestätigt|spekulation(?:en)?|erwartet|geplant|plant|droht|prüft|erwägt|verhandelt|verhandlungen|verfehlt|rückgang|sinkt|senkt|gewinnwarnung|trotz|scheitert|gescheitert|verzögert|abgelehnt|widerrufen|analyst(?:en|s)?|kursziel|price target|lost|loses|cancelled|canceled|rumou?rs?|could|may|might|would|if|no|not|denies|potential|possible|expected|expects|considering|considers|plans|planning|seeks|seeking|bids?|reportedly|allegedly|unconfirmed|failed|fails|failure|delayed|delay|cuts|declines|falls|misses|slows|slowed|stalls|stalled|tumbles|fell|slowdown|warns|warning|slower|lower|despite|prediction|predicts|rejected|withdrawn|unverified)\b",re.I)
RULES=[
 ("major_order",r"\b(?:erhält|gewinnt|sichert sich|bekommt)\s+(?:einen |den |neuen |weiteren )?(?:(?:groß|gross|millionen|milliarden|forschungs)auftrag|auftrag|(?:staatliche )?fördermittel)\b"),
 ("major_order",r"\b(?:erhält|gewinnt|sichert sich)\s+(?:einen |den )?(?:[\d.,]+\s*(?:millionen|milliarden|mio\.?|mrd\.?)\s*(?:euro|usd|dollar)?[- ]*)auftrag\b"),
 ("major_order",r"\b(?:wins|secures|lands|receives|is awarded|has been awarded)\s+(?:a |an |the |new |another )?(?:(?:multi[- ]year|major|large|government|federal|research|million[- ]dollar)\s+)?(?:contract|order|grant)\b"),
 ("major_order",r"\b(?:wins|secures|lands|is awarded)\s+(?:a |an )?(?:[$€£]\s*[\d.,]+\s*(?:million|billion|m|bn)|[\d.,]+\s*(?:million|billion)[ -](?:dollar|euro))\s+(?:(?:government|defense|defence|research)\s+)?contract\b"),
 ("major_order",r"\b(?:selected for (?:the |a )?(?:[\w’'-]+ ){0,5}(?:government|national|federal|public) (?:[\w’'-]+ ){0,5}(?:program(?:me)?|research initiative)|selected to lead (?:a |the )?(?:[\w’'-]+ ){0,8}(?:government|national|federal) (?:[\w’'-]+ ){0,5}consortium|(?:für|fur) (?:ein |das )?(?:staatliches|nationales) (?:forschungsprogramm|förderprogramm) ausgewählt)\b"),
 ("growth",r"\b(?:meldet|erzielt|erreicht)\s+(?:einen |ein )?(?:rekord(?:umsatz|gewinn)|(?:umsatz|gewinn)wachstum)\b"),
 ("growth",r"\b(?:steigert|erhöht)\s+(?:den |seinen |die )?(?:umsatz|gewinn)|(?:umsatz|gewinn)\s+(?:steigt|wächst|verdoppelt sich)\b"),
 ("growth",r"\b(?:hebt (?:die |seine )?(?:(?:jahres|umsatz|gewinn|ergebnis)[ -]?)?prognose an|erhöht (?:die |seine )?(?:jahres|umsatz|gewinn|ergebnis)prognose|raises? (?:its |the )?(?:(?:full[- ]year|annual|revenue|earnings|profit)\s+){0,2}(?:guidance|outlook|forecast))\b"),
 ("growth",r"\b(?:reports|posts)\s+(?:record (?:revenue|profit)|(?:revenue|earnings) growth)|(?:revenue|sales|profit|earnings)\s+(?:rises?|grows?|jumps?|surges?|doubles?)\b"),
 ("growth",r"\b(?:reports|posts)\s+[\d.,]+\s*%\s*(?:(?:q[1-4]|full[- ]year|annual|quarterly|year[- ]over[- ]year|yoy)\s+){0,2}(?:revenue|sales|earnings|profit)\s+growth\b"),
 ("growth",r"\b(?:meldet|erzielt)\s+[\d.,]+\s*(?:%|prozent)\s+(?:umsatz|gewinn)wachstum\b"),
 ("growth",r"\b(?:eröffnet (?:ein |eine |einen )?(?:neues werk|neue fabrik|neuen standort)|opens (?:a )?new (?:factory|plant|production facility))\b"),
 ("innovation",r"\b(?:stellt (?:ein )?neues produkt vor|bringt (?:ein )?neues produkt auf den markt|(?:launches|unveils|introduces) (?:a )?new (?:product|technology)|(?:erhält|sichert sich) (?:ein )?patent|(?:is granted|receives|secures) (?:a )?patent|stellt (?:eine )?neue technologie vor)\b"),
 ("innovation",r"\b(?:achieves (?:a )?(?:major |key )?technological milestone|successfully demonstrates (?:a )?new technology|erreicht (?:einen )?technologischen meilenstein|demonstriert erfolgreich (?:eine )?neue technologie)\b"),
 ("innovation",r"\b(?:erhält (?:die |eine )?(?:marktzulassung|zulassung für)|(?:receives|secures|obtains) (?:fda|ema|regulatory) approval)\b"),
 ("partnership",r"\b(?:schließt|vereinbart|unterzeichnet)\s+(?:eine |einen )?(?:strategische |strategischen )?(?:partnerschaft|kooperation|forschungskooperation|kooperationsvertrag)\b"),
 ("partnership",r"\b(?:forms?|signs?|enter(?:s)?(?: into)?|announce(?:s)?|launch(?:es)?|expands?|broadens?|strengthens?)\s+(?:a |an |the |its )?(?:global |existing |new )?(?:strategic |research )?(?:partnership|alliance|collaboration agreement)\b"),
 ("partnership",r"\b(?:kündigt|meldet|erweitert|vertieft)\s+(?:eine |die |seine )?(?:bestehende |neue )?(?:strategische |forschungs)?(?:partnerschaft|kooperation)(?:\s+an)?\b"),
 ("partnership",r"\b(?:schließt (?:die )?übernahme ab|completes (?:its |the |an )?acquisition|erwirbt (?:eine )?(?:mehrheitsbeteiligung|minderheitsbeteiligung)|acquires (?:a )?(?:majority|minority) stake)\b"),
]
FUTURE_PARTNERSHIP=re.compile(r"\b(?:will|shall|to|plan|intend|aim|set to|about to)\s+(?:form|sign|enter|announce|launch|expand|broaden|strengthen)\b",re.I)
DIRECTION_AMBIGUITY=re.compile(r"\b(?:awards?|awarded)\s+(?:[\w$€£.,-]+\s+){0,6}(?:contract|order|grant)\s+to\b|\bvergibt\s+(?:[\w-]+\s+){0,4}(?:auftrag|fördermittel)\s+an\b",re.I)

def classify(title,recipient=()):
    if "?" in title or UNCERTAIN_OR_NEGATIVE.search(title):
        return set(),"uncertain_or_negative"
    if recipient:
        return set(recipient),"explicit_recipient"
    if DIRECTION_AMBIGUITY.search(title):
        return set(),"unclear_recipient"
    categories=set()
    future_spans=[m.span() for m in FUTURE_PARTNERSHIP.finditer(title)]
    blocked_partnership=False
    for category,pattern in RULES:
        for match in re.finditer(pattern,title,re.I):
            # A future marker must qualify the event itself, not its stated purpose.
            if category=="partnership" and any(start<=match.start()<end for start,end in future_spans):
                blocked_partnership=True
                continue
            categories.add(category)
    if not categories and blocked_partnership:
        return set(),"uncertain_or_negative"
    return categories,"explicit_event" if categories else "missing_explicit_event"

class Comparison:
    def __init__(self):
        self.counts=Counter()
        self.added=Counter()
        self.removed=Counter()
        self.reasons=Counter()
        self.samples={}
        self.sample_keys=set()
    def observe(self,title,recipient,legacy,source=None,url=None):
        old=set(legacy)
        new,reason=classify(title,recipient)
        self.counts["identity_matched_headlines"]+=1
        self.counts["legacy_positive_headlines"]+=bool(old)
        self.counts["shadow_positive_headlines"]+=bool(new)
        self.counts["new_only"]+=bool(new and not old)
        self.counts["old_only"]+=bool(old and not new)
        self.counts["changed_categories"]+=old!=new
        if old and not new:self.reasons[reason]+=1
        self.added.update(new-old)
        self.removed.update(old-new)
        if old!=new:
            group="new_only" if new and not old else "old_only" if old and not new else "changed"
            bucket=self.samples.setdefault(group,[])
            key=(group," ".join(title.casefold().split()),tuple(sorted(old)),tuple(sorted(new)))
            if len(bucket)<30 and key not in self.sample_keys:
                self.sample_keys.add(key)
                bucket.append({"group":group,"title":" ".join(title.split())[:500],
                    "source":str(source or "")[:150],"url":str(url or "")[:2000],
                    "legacy":sorted(old),"shadow":sorted(new),"reason":reason})
    def review_samples(self):
        return [x for group in sorted(self.samples) for x in self.samples[group]]
    def summary(self):
        return {"status":"shadow_only","counts":dict(self.counts),"added_categories":dict(self.added),
                "removed_categories":dict(self.removed),"old_only_reasons":dict(self.reasons)}

def self_test():
    for text,category in [
        ("Example wins $25 million government contract","major_order"),
        ("Example erhält Millionenauftrag","major_order"),
        ("Example raises full-year revenue guidance","growth"),
        ("Example hebt die Jahresprognose an","growth"),
        ("Example receives FDA approval","innovation"),
        ("Example announces potential FDA approval",None),
        ("Example vereinbart eine strategische Partnerschaft","partnership"),
        ("Example: Strategische Partnerschaft?",None),
        ("Example: Umsatzwachstum im Fokus",None),
        ("Example expects major contract",None),
        ("Example awards a major contract to Supplier",None),
        ("Example wins a major contract?",None),
        ("Example could open a new factory",None),
        ("Example analyst raises price target",None),
        ("Example completes the acquisition","partnership"),
        ("Example and Partner Expand Global Strategic Partnership","partnership"),
        ("Example announces strategic partnership with Partner","partnership"),
        ("Example enters strategic alliance with Partner","partnership"),
        ("Example Robotics And Partner Enter Strategic Alliance To Help Manufacturers Produce Metal Parts On-Site","partnership"),
        ("Example Bank and Partner launch strategic partnership for digital wealth management","partnership"),
        ("Example and Partner announce a strategic partnership","partnership"),
        ("OPAL Fuels and Waste Pro Announce Strategic Partnership to Expand RNG and CNG Fueling Infrastructure","partnership"),
        ("Example and Partner announce an alliance to launch new services","partnership"),
        ("Example and Partner plan to launch a partnership to expand services",None),
        ("Example and Partner will expand strategic partnership",None),
        ("Example and Partner to enter strategic alliance to expand services",None),
        ("Example and Partner announce possible partnership to expand services",None),
        ("Example and Partner sign a research alliance","partnership"),
        ("Example and Partner will launch strategic partnership",None),
        ("Example and Partner plan to enter strategic alliance",None),
        ("Example and Partner to announce strategic partnership",None),
        ("Example and Partner could enter strategic alliance",None),
        ("Example and Partner launch strategic partnership?",None),
        ("Example: strategic partnership with Partner - stock analysis",None),
        ("Example reports 97% Q4 revenue growth","growth"),
        ("Example meldet 20 Prozent Umsatzwachstum","growth"),
        ("Example reaffirmed annual revenue growth guidance",None),
        ("Example revenue growth has slowed",None),
        ("Example reports 97% revenue growth but profit fell",None),
        ("Example could announce strategic partnership",None),
    ]:
        cats,_=classify(text)
        assert cats==({category} if category else set()),(text,cats)
    assert classify("Millionenauftrag für Example",["major_order"])[0]=={"major_order"}
    c=Comparison();c.observe("Example wins $25 million government contract",[],[])
    c.observe("Example: Umsatzwachstum im Fokus",[],["growth"])
    assert c.summary()["counts"]["new_only"]==1 and c.summary()["counts"]["old_only"]==1
    assert len(c.review_samples())==2
    for i in range(40):
        c.observe(f"Example {i} wins $25 million government contract",[],[])
    assert len([x for x in c.review_samples() if x["group"]=="new_only"])==30
    print("Opportunity event shadow tests passed")

if __name__=="__main__":
    self_test()
