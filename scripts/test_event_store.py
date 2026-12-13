import sqlite3
import unittest
from event_store import ingest

class TestStore(unittest.TestCase):
    def test_baseline(self):
        e={"event_id":"SEC:1:a","source":"SEC","issuer_id_type":"CIK","issuer_id":"1"}
        with sqlite3.connect(":memory:") as db:
            self.assertEqual(ingest(db,[e],"t1")["historical"],1)
            self.assertEqual(ingest(db,[e],"t2")["known"],1)
            self.assertEqual(ingest(db,[dict(e,event_id="SEC:1:b")],"t3")["new"],1)
            self.assertEqual(ingest(db,[dict(e,event_id="SEC:2:a",issuer_id="2")],"t4")["historical"],1)
            self.assertEqual(ingest(db,[dict(e,category="other")],"t5")["changed"],1)
            self.assertEqual(db.execute("SELECT first_seen,last_seen,historical FROM events WHERE id=?",(e["event_id"],)).fetchone(),("t1","t5",1))
            self.assertEqual(db.execute("SELECT count(*) FROM events").fetchone()[0],3)

if __name__=="__main__":
    unittest.main()
