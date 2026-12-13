"""Internal issuer join, retaining unmatched securities for diagnostics."""
def join_issuers(db, rows):
    db.execute("CREATE TABLE issuers(lei TEXT PRIMARY KEY, name TEXT NOT NULL, country TEXT, entity_status TEXT, registration_status TEXT, city TEXT, legal_form_code TEXT) WITHOUT ROWID")
    batch=[]
    for row in rows:
        lei=row["LEI"].strip()
        name=row["Entity.LegalName"].strip()
        if lei and name:
            batch.append((lei,name,row["Entity.LegalAddress.Country"],row["Entity.EntityStatus"],row["Registration.RegistrationStatus"],row.get("Entity.LegalAddress.City") or None,row.get("Entity.LegalForm.EntityLegalFormCode") or None))
        if len(batch)>=10000:
            db.executemany("INSERT INTO issuers VALUES (?,?,?,?,?,?,?)",batch)
            batch.clear()
    db.executemany("INSERT INTO issuers VALUES (?,?,?,?,?,?,?)",batch)
    db.execute("CREATE VIEW search_directory AS SELECT s.isin,s.lei,i.name,i.country,i.entity_status,i.registration_status FROM securities s JOIN issuers i ON s.lei=i.lei")
    total=db.execute("SELECT count(*) FROM securities").fetchone()[0]
    matched=db.execute("SELECT count(*) FROM search_directory").fetchone()[0]
    issuers=db.execute("SELECT count(*) FROM issuers").fetchone()[0]
    db.commit()
    return {"securities":total,"matched":matched,"unmatched":total-matched,"issuers":issuers}
