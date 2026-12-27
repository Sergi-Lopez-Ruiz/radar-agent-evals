import unittest
from compare import compare, HERE, ROOT, summarize, read
from lab import audit, metrics, qualifies

class Replay(unittest.TestCase):
    def test_independent_inputs(self):
        old=compare(ROOT)
        new=compare(HERE)
        self.assertFalse({r["text"] for r in new}&{r["text"] for r in old})
        self.assertEqual(len(new),40)
        self.assertRaises(ValueError,audit,read(HERE/"results.json"),HERE/"proposal.json")

    def test_consistent_scoring(self):
        for folder,key in ((ROOT,"prior"),(HERE,"revised")):
            data=compare(folder)
            summary=summarize(folder)
            self.assertEqual(metrics(data,key),summary["scores"]["patterns"])
            self.assertTrue(all(r[key]==r["patterns"] for r in data))
            self.assertEqual(qualifies(metrics(data,"original"),metrics(data,key)),
                             "patterns" in summary["eligible_for_more_tests"])

    def test_previous_regressions(self):
        examples=summarize(ROOT)["regressions"]["patterns"]
        fixed=[r for r in compare(ROOT) if r["text"] in examples and r["gold"]==r["revised"]]
        self.assertEqual(len(fixed),2)
