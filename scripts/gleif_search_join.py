"""Internal issuer join, retaining unmatched securities for diagnostics."""
import re
import unicodedata

def normalize_name(name):
    folded = unicodedata.normalize("NFKD", name.casefold())
    return " ".join(re.findall(r"[^\W_]+", "".join(c for c in folded if not unicodedata.combining(c))))

def join_issuers(db, rows):
    db.execute("CREATE TABLE issuer_aliases(lei TEXT, name TEXT, language TEXT, kind TEXT, normalized TEXT, PRIMARY KEY(lei,name,language,kind)) WITHOUT ROWID")
    alias_keys = None
    aliases = []
    db.execute("CREATE TABLE issuers(lei TEXT PRIMARY KEY, name TEXT NOT NULL, country TEXT, entity_status TEXT, registration_status TEXT, city TEXT, legal_form_code TEXT) WITHOUT ROWID")
    batch=[]
    for row in rows:
        if alias_keys is None:
            alias_keys = [k for k in row if re.fullmatch(r"Entity\.(?:OtherEntityNames\.OtherEntityName|TransliteratedOtherEntityNames\.TransliteratedOtherEntityName)\.\d+", k)]
        lei=row["LEI"].strip()
        name=row["Entity.LegalName"].strip()
        if lei and name:
            for key in alias_keys:
                alias = (row.get(key) or "").strip()
                if alias:
                    aliases.append((lei,alias,row.get(key+".xmllang") or "",row.get(key+".type") or "",normalize_name(alias)))
            if len(aliases)>=10000:
                db.executemany("INSERT OR IGNORE INTO issuer_aliases VALUES (?,?,?,?,?)",aliases)
                aliases.clear()
            batch.append((lei,name,row["Entity.LegalAddress.Country"],row["Entity.EntityStatus"],row["Registration.RegistrationStatus"],row.get("Entity.LegalAddress.City") or None,row.get("Entity.LegalForm.EntityLegalFormCode") or None))
        if len(batch)>=10000:
            db.executemany("INSERT INTO issuers VALUES (?,?,?,?,?,?,?)",batch)
            batch.clear()
    db.executemany("INSERT INTO issuers VALUES (?,?,?,?,?,?,?)",batch)
    db.executemany("INSERT OR IGNORE INTO issuer_aliases VALUES (?,?,?,?,?)",aliases)
    db.execute("CREATE VIEW search_directory AS SELECT s.isin,s.lei,i.name,i.country,i.entity_status,i.registration_status FROM securities s JOIN issuers i ON s.lei=i.lei")
    total=db.execute("SELECT count(*) FROM securities").fetchone()[0]
    matched=db.execute("SELECT count(*) FROM search_directory").fetchone()[0]
    issuers=db.execute("SELECT count(*) FROM issuers").fetchone()[0]
    db.execute("CREATE VIRTUAL TABLE issuer_name_index USING fts5(lei UNINDEXED, normalized, tokenize='trigram')")
    db.create_function("normalize_name",1,normalize_name,deterministic=True)
    db.execute("INSERT INTO issuer_name_index SELECT lei,normalize_name(name) FROM issuers")
    db.execute("INSERT INTO issuer_name_index SELECT lei,normalized FROM issuer_aliases")
    db.execute("CREATE INDEX securities_lei_idx ON securities(lei)")
    db.commit()
    return {"securities":total,"matched":matched,"unmatched":total-matched,"issuers":issuers}
