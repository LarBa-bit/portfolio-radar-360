"""Provider-neutral EU disclosure schema. No network access or live providers yet."""
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from eu_events import classify

TYPES={"ad_hoc","corporate_news","directors_dealings","voting_rights","takeover","other"}
def valid_isin(value):
    if not isinstance(value,str) or not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]",value):
        return False
    digits="".join(str(ord(c)-55) if c.isalpha() else c for c in value)
    return sum(sum(map(int,str(int(c)*(2 if i%2 else 1)))) for i,c in enumerate(reversed(digits)))%10==0

def normalize(raw):
    """Validate metadata; never infer issuer identity from a headline."""
    def field(key,limit):
        value=raw.get(key)
        if not isinstance(value,str) or not value.strip() or len(value.strip())>limit:
            raise ValueError(key)
        return value.strip()
    source=field("source",80)
    company=field("company",300)
    title=field("title",1000)
    url=field("url",2048)
    u=urlsplit(url)
    if u.scheme!="https" or not u.hostname or u.username or u.password or any(c.isspace() for c in url):
        raise ValueError("url")
    published=datetime.fromisoformat(field("published_at",64).replace("Z","+00:00"))
    if published.utcoffset() is None:
        raise ValueError("timezone required")
    kind=field("type",40)
    if kind not in TYPES:
        raise ValueError("type")
    isin=raw.get("isin")
    if isin is not None:
        if not isinstance(isin,str) or not valid_isin(isin.strip().upper()):
            raise ValueError("isin")
        isin=isin.strip().upper()
    return {"id":hashlib.sha256((source+"\n"+url).encode()).hexdigest(),
            "source":source,"company":company,"isin":isin,"title":title,"url":url,
            "published_at":published.astimezone(timezone.utc).isoformat(),
            "type":kind,"identity_status":"unverified",**classify(title,kind)}

def empty_output():
    return {"schema_version":1,"updated":datetime.now(timezone.utc).isoformat(),
            "status":"awaiting_approved_sources","sources":[],"errors":[],"items":[]}

if __name__=="__main__":
    result=empty_output()
    Path("eu_filings.json").write_text(json.dumps(result,ensure_ascii=False),encoding="utf-8")
    print("EU filings: awaiting approved sources; 0 published items")
