import tempfile,unittest,sqlite3
from pathlib import Path
from team import review,setup
from inbox import connect,import_round
from journal import report
from monitor import fragment

class MonitorTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"test.db"
        self.db=connect(self.path)
        self.addCleanup(self.db.close)
        import_round(self.db,1)
        report(self.db)
        setup(self.db)

    def test_two_phases(self):
        def fake(prompt):
            return dict(reply=dict(mensaje="<unsafe>" if "Mensajes anteriores" not in prompt else "réplica"),
                        usage=dict(input_tokens=42,output_tokens=8,cached_input_tokens=20))
        rows=review(self.path,fake,True)
        view=fragment(self.db)
        self.assertIn("6 / 6",view)
        self.assertIn("300",view)
        self.assertIn("réplica",view)
        self.assertNotIn("<unsafe>",view)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM decisions").fetchone()[0],0)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM outbox WHERE kind='team'").fetchone()[0],1)
        self.assertEqual(rows[-1]["state"],"done")
        self.assertEqual(len([r for r in rows if r["state"]=="message"]),6)

    def test_failed_phase(self):
        def fail(prompt):
            raise RuntimeError("private message")
        result=review(self.path,fail)
        self.assertEqual(result[-1]["state"],"failed")
        self.assertNotIn("private message",fragment(self.db))
        self.assertNotIn("réplica",fragment(self.db))
        self.assertEqual(max(r["phase"] for r in result),1)

    def test_selective_replies(self):
        def fake(prompt):
            return dict(reply=dict(mensaje="01 02 05 06",contraste="¿Prorrateo?" if prompt.startswith("ingeniero.") else ""),
                        usage=dict(input_tokens=42,output_tokens=8))
        rows=review(self.path,fake,True,"compact")
        self.assertEqual([r["role"] for r in rows if r["phase"]==2 and r["state"]=="message"],["auditor"])
        self.assertIn("4 / 4",fragment(self.db))
        review(self.path,lambda _:self.fail(),True,"compact")
        self.assertIn("Sin consumo nuevo",fragment(self.db))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM outbox WHERE kind='team'").fetchone()[0],1)
        self.db.execute("UPDATE cases SET status='answered' WHERE id='02'")
        self.db.commit()
        rows=review(self.path,fake,True,"compact")
        self.assertEqual(sum(r["state"]=="message" and r["phase"]==1 for r in rows),2)

    def test_empty(self):
        self.db.execute("UPDATE cases SET status='answered'")
        self.db.commit()
        self.assertRaises(ValueError,review,self.path,None,False,"compact")

    def test_adaptive_partial_cache(self):
        calls=[]
        def fake(prompt):
            calls.append(prompt)
            return dict(reply=dict(mensaje="01 02 05 06",contraste=""),
                        usage=dict(input_tokens=42,output_tokens=8))
        review(self.path,fake,True,"batch")
        self.assertEqual(len(calls),2)
        rows=review(self.path,fake,True,"adaptive")
        self.assertEqual(len(calls),2)
        self.assertEqual(sum(r["state"]=="history" for r in rows),2)
        self.assertIn("2 revisiones reutilizadas",fragment(self.db))
        self.db.execute("UPDATE cases SET status='answered' WHERE id='02'")
        self.db.commit()
        rows=review(self.path,fake,True,"adaptive")
        self.assertEqual(len(calls),3)
        self.assertEqual([r["role"] for r in rows if r["state"]=="message"],["ingeniero"])
        self.assertEqual([r["role"] for r in rows if r["state"]=="history"],["auditor"])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM decisions").fetchone()[0],0)

    def test_unclear_requires_local(self):
        from adaptive import dispatch_adaptive
        class Fake:
            def score(self,*args):
                return dict(logits=[2,1,0],answer="I",input_tokens=27)
        jobs,steps=dispatch_adaptive({"planes":[{"casos":{"12":"Check the terms"}}]},Fake())
        self.assertEqual(steps[0]["via"],"Qwen")
        self.assertIn("investigador",jobs)

    def test_local_grouping(self):
        class FakeModel:
            def score(self,text,prompt,labels):
                return dict(logits=[1,3,2],answer="E",input_tokens=50)
        def fake(prompt):
            return dict(reply=dict(mensaje="01 02 05 06",contraste=""),
                        usage=dict(input_tokens=42,output_tokens=8))
        model=FakeModel()
        rows=review(self.path,fake,True,"local",local_model=model)
        self.assertEqual(sum(r["state"]=="message" for r in rows),2)
        view=fragment(self.db)
        self.assertIn("102 tokens locales",view)
        self.assertIn("2 / 2",view)
        self.assertIn("100",view)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM decisions").fetchone()[0],0)
        review(self.path,lambda _:self.fail(),True,"local",local_model=model)
        self.assertIn("Sin consumo nuevo",fragment(self.db))

    def test_local_failure(self):
        class Broken:
            def score(self,*args):
                raise ValueError("unavailable")
        with self.assertRaises(ValueError):
            review(self.path,lambda _:self.fail(),True,"local",local_model=Broken())
        self.assertIn("Incompleta",fragment(self.db))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM decisions").fetchone()[0],0)

    def test_batch_missing_case_is_not_reused(self):
        def fake(prompt):
            return dict(reply=dict(mensaje="01 02 06",contraste=""),
                        usage=dict(input_tokens=42,output_tokens=8))
        for _ in range(2):
            rows=review(self.path,fake,True,"batch")
            self.assertEqual(rows[-1]["state"],"failed")
            self.assertIn("Por temas",fragment(self.db))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM decisions").fetchone()[0],0)
