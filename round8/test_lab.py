import json, unittest
from lab import audit, literals, metrics, qualifies, ROOT, read
from research import validate, evidence
from sentry_read import collect, fetch

class Checks(unittest.TestCase):
    def test_on_demand_with_recorded_boundaries(self):
        from unittest.mock import patch
        import tempfile
        from pathlib import Path
        import hindsight
        from research import save
        obs=read(ROOT/"observations.json")
        def fake(org,project,key,token):
            text,cues,sources=obs[key]
            return key,json.dumps([text]),json.dumps(dict(cues=cues,sources=sources))
        def replay(model,proposal,out):
            save(out,read(ROOT/"results.json"))
        with tempfile.TemporaryDirectory() as d, patch.dict("os.environ",dict(
            SENTRY_ORG="example",SENTRY_PROJECT_ID="1",SENTRY_AUTH_TOKEN="unused")), \
            patch("research.ask",side_effect=[read(ROOT/"selection.json"),read(ROOT/"proposal.json")]) as ask, \
            patch("hindsight.fetch",side_effect=fake) as get, patch("hindsight.run",side_effect=replay):
            folder=Path(d)/"shadow"
            hindsight.investigate(folder,{k:k for k in obs},None,ROOT)
            self.assertEqual(get.call_count,3)
            self.assertEqual(ask.call_count,2)
            for args in ask.call_args_list:
                self.assertIn("eligible_for_more_tests",args.args[0])
            self.assertEqual(read(folder/"findings.json")["eligible_for_more_tests"],[])
            self.assertRaises(FileExistsError,hindsight.investigate,folder,{},None,ROOT)

    def test_trace_join(self):
        selection=read(ROOT/"selection.json")
        observations=read(ROOT/"observations.json")
        def fake(key):
            text,cues,sources=observations[key]
            return key,json.dumps([text]),json.dumps(dict(cues=cues,sources=sources))
        self.assertEqual(collect(selection,fake),observations)
        observations["R7-02"][0]="unmatched"
        with self.assertRaises(ValueError):
            collect(selection,fake)

    def test_invalid_request(self):
        with self.assertRaises(ValueError):
            fetch("bad/url","1","0"*32,"unused")
        with self.assertRaises(ValueError):
            collect({"reply":{"requests":["R7-02"]*3}},lambda _:None)

    def test_pattern(self):
        self.assertTrue(literals("€23–€41",["@ - @"]))
        self.assertFalse(literals("from 10 to 11. Pay EUR 20",["from @ to @"]))
        self.assertTrue(literals("zwischen 12 und 22 Euro",["zwischen # und @"]))

    def test_no_code(self):
        reply=read(ROOT/"proposal.json")["reply"]
        validate(reply)
        with self.assertRaises(ValueError):
            validate(dict(reply,patterns=[".*@"]))
        with self.assertRaises(ValueError):
            validate(dict(reply,deploy=True))

    def test_fail_closed(self):
        a=dict(correct=8,unsafe=8,wrong=1,reviews=2,new_unsafe=0)
        b=dict(a,unsafe=4)
        self.assertTrue(qualifies(a,b))
        for change in (dict(correct=7),dict(unsafe=8),dict(wrong=2),dict(reviews=7),dict(new_unsafe=1)):
            self.assertFalse(qualifies(a,dict(b,**change)))

    def test_archive(self):
        data=read(ROOT/"results.json")
        path=ROOT/"proposal.json"
        rows=audit(data,path)
        self.assertEqual(len(rows),40)
        self.assertEqual(sum(r["gold"]=="-" for r in rows),20)
        data["calls"][0]["prompt"]["answer"]="Z"
        with self.assertRaises(ValueError):
            audit(data,path)
