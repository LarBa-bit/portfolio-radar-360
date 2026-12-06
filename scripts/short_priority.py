"""Experimental short research priority; no changes to investment scores."""
import json
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from short_companies import holder_key

def assess(company,today,source_verified=False):
    positions=company["positions"]
    result=dict(level="insufficient_data",reasons=[],qualifying_holders=[],experimental=True)
    if not positions:
        result["reasons"].append("Keine auswertbaren öffentlichen Positionen")
        return result
    result["level"]="observe"
    result["reasons"].append("Öffentliche Positionen vorhanden")
    if not source_verified or any(company.get(k) for k in ("excluded_conflicts","stale_holders","sum_exceeds_100","below_threshold_holders")):
        result["reasons"].append("Datenabdeckung oder Quellenaktualität nicht ausreichend bestätigt")
        return result
    seen=set()
    qualifying=[]
    for p in positions:
        key=holder_key(p["holder"])
        if key in seen:
            result["reasons"].append("Mehrdeutige Inhaberidentität")
            return result
        seen.add(key)
        try:
            last=date.fromisoformat(p["position_date"])
            base=date.fromisoformat(p["baseline_7d_date"])
            delta=Decimal(str(p["delta_7d_pp"]))
            # Require a baseline exactly seven days ago and a recent new report.
            if not delta.is_finite() or not (today-timedelta(days=7)==base<last<=today):
                raise ValueError("comparison")
        except (ValueError,TypeError,KeyError,InvalidOperation):
            result["reasons"].append("Kein belastbarer Sieben-Tage-Vergleich für alle Inhaber")
            return result
        if delta>=Decimal("0.20"):
            qualifying.append(dict(holder=p["holder"],delta_pp=str(delta),baseline_date=base.isoformat(),position_date=last.isoformat()))
    result["qualifying_holders"]=qualifying
    if qualifying:
        result["level"]="high" if len(qualifying)>=2 else "elevated"
        result["reasons"].append(str(len(qualifying))+" Inhaber mit mindestens 0,20 Prozentpunkten Aufbau")
    return result

def main():
    data=json.loads(Path("short_companies.json").read_text(encoding="utf-8"))
    if data.get("schema_version")!=1 or not isinstance(data.get("companies"),list):
        raise SystemExit("Invalid short companies")
    # No approved provider or verified freshness contract exists yet.
    rows=[dict(source=c["source"],isin=c["isin"],**assess(c,datetime.now(timezone.utc).date())) for c in data["companies"]]
    Path("short_priority.json").write_text(json.dumps(dict(schema_version=1,status=data["status"],items=rows),ensure_ascii=False),encoding="utf-8")
    print("Short research priorities: "+str(len(rows)))

if __name__=="__main__": main()
