"""Conservative issuer and security identity resolution."""
import re
import unicodedata

def normalize(value):
    return " ".join(unicodedata.normalize("NFKC", str(value)).casefold().split())

class IdentityIndex:
    def __init__(self, rows):
        self.index = {}
        for row in rows:
            issuer = row["issuer_id"]
            for field in ("isin", "wkn", "cik", "name"):
                if row.get(field):
                    self.add(field, row[field], issuer)
            for alias in row.get("aliases", []):
                self.add("name", alias, issuer)
            for listing in row.get("listings", []):
                if listing.get("mic") and listing.get("ticker"):
                    self.add("listing", listing["mic"] + ":" + listing["ticker"], issuer)

    def key(self, field, value):
        value = normalize(value)
        if field == "cik" and re.fullmatch(r"[0-9]{1,10}", value):
            value = value.lstrip("0") or "0"
        return field, value

    def add(self, field, value, issuer):
        self.index.setdefault(self.key(field, value), set()).add(issuer)

    def resolve(self, **identifiers):
        supported = {"isin", "wkn", "cik", "name", "listing"}
        sets = []
        for field, value in identifiers.items():
            if field not in supported:
                raise ValueError("Unsupported identifier")
            if value:
                sets.append(self.index.get(self.key(field, value), set()))
        if not sets or not any(sets):
            return {"status": "unknown", "issuer_id": None}
        if not all(sets):
            return {"status": "unverified", "issuer_id": None}
        matches = set.intersection(*sets)
        if len(matches) == 1:
            return {"status": "matched", "issuer_id": next(iter(matches))}
        return {"status": "ambiguous" if matches else "conflict", "issuer_id": None}
