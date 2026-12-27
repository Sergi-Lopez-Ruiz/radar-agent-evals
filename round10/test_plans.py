import unittest,json
from inbox import connect,import_round,snapshot
from plans import queue,validate,choose,interval
from journal import report,flush,envelope
from cards import render

class Plans(unittest.TestCase):
    def setUp(self):
        self.db=connect(":memory:")
        import_round(self.db,1)
        self.parent=report(self.db)
        self.ready=queue(self.db)[0]
        self.token=next(k for k,(_,rs) in self.ready.items() if len(rs)==2)

    def test_complete(self):
        self.assertEqual(len(self.ready),3)
        html=render(self.db,"test")
        self.assertEqual(html.count(b'type="radio"'),9)
        self.assertNotIn(b"checked",html.split(b"</style>")[1])
        for plan,_ in self.ready.values():
            self.assertRaises(ValueError,validate,dict(plan,options=plan["options"][:2]))
        self.assertRaises(ValueError,choose,self.db,self.token,"9")
        self.assertRaises(ValueError,interval,{"validation":{"n":0,"correct":0}})

    def test_recover_offline(self):
        from archive_local import backup,verify,Path,tempfile
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d).resolve()
            before,_=backup(self.db,folder)
            choose(self.db,self.token,"2")
            after,_=backup(self.db,folder)
            self.assertEqual(verify(before,folder/"before.db"),[24,72,0,1])
            self.assertEqual(verify(after,folder/"after.db"),[24,72,2,2])
            self.assertRaises(FileExistsError,verify,after,folder/"before.db")
            html=(folder/"Informe.html").read_text(encoding="utf8")
            self.assertIn("Elegida",html)
            self.assertNotIn("<form",html)

    def test_atomic_and_retry(self):
        choose(self.db,self.token,"2")
        self.assertEqual(sum(r["status"]=="answered" for r in snapshot(self.db)),2)
        self.assertRaises(KeyError,choose,self.db,self.token,"1")
        self.assertEqual(len(queue(self.db)[0]),2)
        report(self.db)
        flush(self.db,lambda *_:503)
        sent=[]
        def accept(key,body):
            sent.append(json.loads(body))
            self.assertIn(b"attachment",envelope(key,body))
            return 200
        flush(self.db,accept)
        flush(self.db,accept)
        self.assertEqual(len(sent),2)
        self.assertEqual(sent[1]["report_id"],self.parent)
        self.assertEqual(sent[1]["choice"],3)
        self.assertEqual(sent[1]["plan"],sent[0]["plans"][self.token])

    def test_rollback(self):
        self.db.execute("CREATE TRIGGER broken BEFORE INSERT ON decisions BEGIN SELECT RAISE(ABORT,'test'); END")
        import sqlite3
        self.assertRaises(sqlite3.IntegrityError,choose,self.db,self.token,"0")
        self.assertEqual(len(queue(self.db)[0]),3)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM outbox").fetchone()[0],1)
