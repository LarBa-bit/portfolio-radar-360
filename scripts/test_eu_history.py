import unittest
from datetime import datetime,timedelta,timezone
from eu_history import merge

class HistoryTests(unittest.TestCase):
    now=datetime(2026,12,6,tzinfo=timezone.utc)
    def row(self,age=1,**kw):
        return dict({"source":"fixture-a","company":"Example AG","isin":"DE0007164600","title":"Unternehmen erhält neuen Großauftrag","url":"https://example.invalid/a","type":"ad_hoc","published_at":(self.now-timedelta(days=age)).isoformat()},**{}) | kw
    def run_merge(self,current,previous=()):
        return merge(current,list(previous),self.now)
    def test_retention(self):
        self.assertEqual(len(self.run_merge([], [self.row(29),self.row(31)])[0]),1)
    def test_boundary(self):
        self.assertEqual(len(self.run_merge([self.row(30)])[0]),1)
    def test_future(self):
        self.assertEqual(self.run_merge([self.row(-1)])[0],[])
    def test_exact(self):
        items,stats=self.run_merge([self.row()],[self.row()])
        self.assertEqual((len(items),stats["exact_duplicates"]),(1,1))
    def test_update(self):
        items,_=self.run_merge([self.row(title="Korrigierte Meldung")],[self.row()])
        self.assertEqual(items[0]["title"],"Korrigierte Meldung")
    def test_cross_provider(self):
        items,stats=self.run_merge([self.row(),self.row(source="fixture-b",url="https://example.invalid/b")])
        self.assertEqual((len(items),stats["possible_pairs"]),(2,1))
        self.assertEqual(items[0]["possible_duplicates"],[items[1]["id"]])
    def test_no_isin(self):
        self.assertEqual(self.run_merge([self.row(isin=None),self.row(source="b",isin=None)])[1]["possible_pairs"],0)
    def test_different_isin(self):
        self.assertEqual(self.run_merge([self.row(),self.row(source="b",isin="DE0007236101")])[1]["possible_pairs"],0)
    def test_different_date(self):
        self.assertEqual(self.run_merge([self.row(),self.row(5,source="b")])[1]["possible_pairs"],0)
    def test_different_title(self):
        self.assertEqual(self.run_merge([self.row(),self.row(source="b",title="Unternehmen storniert neuen Großauftrag")])[1]["possible_pairs"],0)
    def test_invalid(self):
        self.assertEqual(self.run_merge([None,self.row(url="http://example.invalid")])[1]["invalid_rows"],2)
    def test_outage(self):
        self.assertEqual(len(self.run_merge([], [self.row()])[0]),1)
    def test_empty(self):
        self.assertEqual(self.run_merge([])[0],[])

if __name__=="__main__": unittest.main()
