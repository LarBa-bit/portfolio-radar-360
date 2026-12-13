"""Join public security classifications with issuer identifiers."""
from datetime import datetime, timezone


def join_security(db, summary):
    isin = summary['isin']
    leis = [row[0] for row in db.execute('SELECT lei FROM mapping WHERE isin=? ORDER BY lei', (isin,))]
    return {
        **summary,
        'issuer_lei': leis[0] if len(leis) == 1 else None,
        'issuer_mapping_status': 'unique' if len(leis) == 1 else 'ambiguous' if leis else 'missing',
        'sources': {'classification': 'OpenFIGI', 'issuer_mapping': 'GLEIF'},
        'retrieved_at': datetime.now(timezone.utc).isoformat(),
    }
