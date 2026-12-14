import json
import sqlite3
import unittest
from insider_store import ingest

class TestStore(unittest.TestCase):
    def test_replay(self):
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE events(id TEXT PRIMARY KEY,payload TEXT)")
            db.execute("INSERT INTO events VALUES (?,?)",("a",json.dumps({"issuer_id":"0000320193","source":"SEC","source_form":"4"})))
            db.commit()
            doc={"event_id":"a","issuer_cik":"0000320193","form":"4","transactions":[{"code":"S"},{"code":"S"}]}
            self.assertEqual(ingest(db,[doc],"t1")["new_rows"],2)
            self.assertEqual(ingest(db,[doc],"t2")["known_documents"],1)
            self.assertEqual(db.execute("SELECT count(*) FROM insider_transactions").fetchone()[0],2)
            self.assertEqual(ingest(db,[dict(doc,transactions=[{"code":"P"}])],"t3")["changed_documents"],1)
            self.assertEqual(db.execute("SELECT count(*) FROM insider_transactions").fetchone()[0],1)
            self.assertEqual(db.execute("SELECT first_seen FROM insider_documents").fetchone()[0],"t1")
            with self.assertRaises(ValueError):
                ingest(db,[dict(doc,event_id="missing")],"t4")

if __name__=="__main__":
    unittest.main()
