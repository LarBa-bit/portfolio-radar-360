"""Parse Form 4 XML without inferring investment signals or owner allocation."""
from decimal import Decimal, InvalidOperation
import xml.etree.ElementTree as ET

CODES={"P":"purchase","S":"sale","A":"award","M":"exercise_or_conversion","F":"tax_or_exercise_payment","G":"gift"}

def number(value):
    try:
        n=Decimal(value)
        return n if n.is_finite() and n>=0 else None
    except (InvalidOperation,TypeError):
        return None

def parse(raw, expected_cik):
    if len(raw)>2000000 or b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("Unsafe or oversized XML")
    root=ET.fromstring(raw)
    if root.tag!="ownershipDocument" or root.findtext("documentType") not in {"4","4/A"}:
        raise ValueError("Not Form 4")
    if (root.findtext("issuer/issuerCik") or "").zfill(10)!=expected_cik:
        raise ValueError("Issuer mismatch")
    owners=[]
    for o in root.findall("reportingOwner"):
        owners.append({"name":o.findtext("reportingOwnerId/rptOwnerName"),"cik":o.findtext("reportingOwnerId/rptOwnerCik"),"director":o.findtext("reportingOwnerRelationship/isDirector"),"officer":o.findtext("reportingOwnerRelationship/isOfficer"),"ten_percent_owner":o.findtext("reportingOwnerRelationship/isTenPercentOwner"),"other":o.findtext("reportingOwnerRelationship/isOther"),"title":o.findtext("reportingOwnerRelationship/officerTitle")})
    rows=[]
    for table,tag in [("nonDerivativeTable","nonDerivativeTransaction"),("derivativeTable","derivativeTransaction")]:
        for t in root.findall(table+"/"+tag):
            code=t.findtext("transactionCoding/transactionCode")
            shares=number(t.findtext("transactionAmounts/transactionShares/value"))
            price=number(t.findtext("transactionAmounts/transactionPricePerShare/value"))
            direction=t.findtext("transactionAmounts/transactionAcquiredDisposedCode/value")
            kind=CODES.get(code,"other")
            if (code=="P" and direction!="A") or (code=="S" and direction!="D"):
                kind="unclassified"
            rows.append({"table":table,"security":t.findtext("securityTitle/value"),"date":t.findtext("transactionDate/value"),"code":code,"category":kind,"direction":direction,"shares":str(shares) if shares is not None else None,"price":str(price) if price is not None else None,"reported_value_estimate":str(shares*price) if shares is not None and price is not None and table=="nonDerivativeTable" and kind in {"purchase","sale"} else None,"shares_after":t.findtext("postTransactionAmounts/sharesOwnedFollowingTransaction/value"),"ownership":t.findtext("ownershipNature/directOrIndirectOwnership/value"),"footnote_ids":sorted({f.get("id") for f in t.iter("footnoteId") if f.get("id")})})
    return {"issuer_cik":expected_cik,"form":root.findtext("documentType"),"owners":owners,"transactions":rows,"footnotes":{f.get("id"): "".join(f.itertext()) for f in root.findall("footnotes/footnote")},"rule_10b5_1":root.findtext("aff10b5One"),"identity_verified":False}
