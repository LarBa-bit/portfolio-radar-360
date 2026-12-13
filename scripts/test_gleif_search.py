import io
import sqlite3
import unittest
from gleif_search_mapping import ingest
from issuer_search import search, stock_evidence, search_ticker
from gleif_search_join import join_issuers, normalize_name

class TestDirectory(unittest.TestCase):
    def test_ticker_candidates(self):
        a={"isin":"DE0007030009","category":"stock","status":"classified","issuer_lei":"A"*20,
           "issuer_mapping_status":"unique","listings":[{"ticker":"EX","exchange_code":"GR"},{"ticker":"EX","exchange_code":"US"},{"ticker":"EX","exchange_code":"GR"}]}
        b={"isin":"US0000000001","category":"etp","status":"subtype_unverified","issuer_mapping_status":"missing",
           "listings":[{"ticker":"EX","exchange_code":"GR"}]}
        records=[a,b]
        self.assertEqual(len(search_ticker(records," ex ")),3)
        self.assertEqual(len(search_ticker(records,"EX","gr")),2)
        self.assertEqual(search_ticker(records,"EX","US")[0]["isin"],a["isin"])
        self.assertIsNone(search_ticker(records,"EX","GR")[1]["issuer_lei"])
        self.assertEqual(search_ticker(records,"E"),[])
        self.assertEqual(search_ticker(records,""),[])
        self.assertEqual(len(search_ticker(records,"EX",limit=1)),1)

    def test_stock_priority(self):
        with sqlite3.connect(":memory:") as db:
            a="A"*20
            b="B"*20
            ingest(db,io.StringIO(f"ISIN,LEI\nDE0007030009,{a}\nUS0000000001,{b}\n"))
            base={"Entity.LegalAddress.Country":"DE","Entity.EntityStatus":"ACTIVE","Registration.RegistrationStatus":"ISSUED"}
            join_issuers(db,[dict(base,LEI=a,**{"Entity.LegalName":"Example Holdings AG"}),dict(base,LEI=b,**{"Entity.LegalName":"Example GmbH"})])
            evidence={"issuer_lei":a,"issuer_mapping_status":"unique","issuer_details_status":"found","category":"stock","status":"classified","listings":[{"ticker":"EX","exchange_code":"GR"}]}
            self.assertEqual(stock_evidence([evidence,dict(evidence,issuer_lei=b,category="etp")]),[a])
            self.assertEqual(stock_evidence([dict(evidence,issuer_mapping_status="ambiguous")]),[])
            self.assertEqual(stock_evidence([dict(evidence,listings=[])]),[])
            self.assertEqual([r["lei"] for r in search(db,"example")],[b,a])
            self.assertEqual([r["lei"] for r in search(db,"example",stock_leis=[a])],[a,b])
            self.assertEqual([r["lei"] for r in search(db,"US0000000001",stock_leis=[a])],[b])

    def test_mapping_and_join(self):
        with sqlite3.connect(":memory:") as db:
            a="A"*20
            b="B"*20
            data=f"ISIN,LEI\nDE0007030009,{a}\nDE0007030009,{a}\nUS0000000001,{b}\nUS0000000002,{a}\nUS0000000002,{b}\ninvalid,{a}\n"
            stats=ingest(db,io.StringIO(data))
            self.assertEqual(stats,{"unique_isins":2,"ambiguous_isins":1,"invalid_rows":1})
            self.assertEqual(db.execute("SELECT count(*) FROM mapping").fetchone()[0],4)
            self.assertEqual(db.execute("SELECT isin FROM ambiguous_isins").fetchall(),[("US0000000002",)])
            self.assertEqual(db.execute("SELECT isin,lei FROM securities ORDER BY isin").fetchall(),[("DE0007030009",a),("US0000000001",b)])
            row={"LEI":a,"Entity.LegalName":"Example AG","Entity.LegalAddress.Country":"DE","Entity.EntityStatus":"ACTIVE","Registration.RegistrationStatus":"ISSUED","Entity.LegalAddress.City":"Berlin","Entity.LegalForm.EntityLegalFormCode":"TEST"}
            key="Entity.OtherEntityNames.OtherEntityName.1"
            row.update({key:"Börse AG",key+".type":"PREVIOUS_LEGAL_NAME",key+".xmllang":"de"})
            result=join_issuers(db,[row])
            self.assertEqual(db.execute("SELECT name,language,kind,normalized FROM issuer_aliases").fetchone(),("Börse AG","de","PREVIOUS_LEGAL_NAME","borse ag"))
            self.assertEqual(normalize_name("APPLE Computer, Inc."),"apple computer inc")
            self.assertEqual(result,{"securities":2,"matched":1,"unmatched":1,"issuers":1})
            self.assertEqual(db.execute("SELECT name FROM search_directory").fetchone()[0],"Example AG")
            self.assertEqual(db.execute("SELECT city,legal_form_code FROM issuers").fetchone(),("Berlin","TEST"))
            for query in ("DE0007030009","example","BORSE AG"):
                self.assertEqual([r["lei"] for r in search(db,query)],[a])
            self.assertEqual(search(db,"zzzz"),[])
            self.assertEqual(search(db,""),[])

if __name__=="__main__":
    unittest.main()
