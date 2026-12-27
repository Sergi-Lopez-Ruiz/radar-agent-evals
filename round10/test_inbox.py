import unittest,tempfile
from pathlib import Path
from inbox import connect,import_round,answer,snapshot,submit,ROLES
from desk import render

class QueueTests(unittest.TestCase):
    def test_batch(self):
        db=connect(":memory:")
        import_round(db,1)
        import_round(db,1)
        rows=snapshot(db)
        self.assertEqual(len(rows),24)
        self.assertEqual(sum(len(r["events"]) for r in rows),72)
        self.assertEqual([r["id"] for r in rows if r["status"]=="pending"],["01","02","05","06"])
        self.assertEqual(rows[-1]["status"],"agreed")
        self.assertEqual(render(db,"test").count(b"<form "),3)

    def test_immediate(self):
        db=connect(":memory:")
        submit(db,"k","a",1,ROLES[0],"?","policy")
        self.assertEqual(snapshot(db)[0]["status"],"pending")
        for role in ROLES[1:]:
            submit(db,"k","a",1,role,"B","a")
        self.assertEqual(snapshot(db)[0]["status"],"pending")

    def test_deadlock(self):
        db=connect(":memory:")
        for turn in (1,2,3):
            for role,vote in zip(ROLES,"AAB"):
                submit(db,"k","a",turn,role,vote,"test")
            self.assertEqual(snapshot(db)[0]["status"],"pending" if turn==3 else "working")
        self.assertRaises(ValueError,submit,db,"k","a",4,ROLES[0],"B","test")

    def test_answers(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"q.db"
            db=connect(path)
            import_round(db,1)
            answer(db,"02","<test>")
            db.close()
            db=connect(path)
            import_round(db,1)
            self.assertRaises(ValueError,answer,db,"02","other")
            self.assertRaises(ValueError,answer,db,"03","other")
            self.assertEqual(snapshot(db)[1]["answer"],"<test>")
            self.assertIn(b"&lt;test&gt;",render(db,"test"))
            db.close()
