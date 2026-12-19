import sqlite3
import unittest
from mar_source_probe import prepare_notice_candidates, storage_replay
from mar_store import ingest

class TestStore(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        base="Date of the transaction: 2026-01-01 ISIN: DE0006231004 Date of publication: 2026-01-02"
        self.rows=prepare_notice_candidates([base,base+" Additional context"])
    def test_baseline_replay(self):
        self.assertEqual(ingest(self.db,self.rows,"t1")["historical"],2)
        r=ingest(self.db,self.rows,"t2")
        self.assertEqual(r,{"historical":0,"newly_observed":0,"known":2,"changed_metadata":0})
        self.assertEqual(self.db.execute("SELECT DISTINCT first_seen,last_seen,historical FROM mar_candidates").fetchall(),[("t1","t2",1)])
    def test_new_and_metadata(self):
        ingest(self.db,self.rows[:1],"t1")
        self.assertEqual(ingest(self.db,self.rows,"t2")["newly_observed"],1)
        row=dict(self.rows[0],review_reasons=["test"],status="review_required")
        self.assertEqual(ingest(self.db,[row],"t3")["changed_metadata"],1)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM mar_candidates").fetchone()[0],2)
    def test_rollback(self):
        with self.assertRaises(ValueError):
            ingest(self.db,[self.rows[0],dict(self.rows[1],candidate_id="bad")],"t1")
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM mar_candidates").fetchone()[0],0)
        self.assertEqual(ingest(self.db,self.rows,"t2")["historical"],2)
    def test_live_replay_helper(self):
        result=storage_replay(self.rows)
        self.assertEqual(result["stored"],2)
        self.assertEqual(result["review_required"],1)
        self.assertEqual(result["replay"]["known"],2)
        self.assertTrue(result["payloads_preserved"])
    def test_empty(self):
        with self.assertRaises(ValueError):
            ingest(self.db,[],"t1")

if __name__=="__main__":
    unittest.main()
