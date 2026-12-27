import copy
import json
import unittest
from report import validate, table
from investigate import ROOT, investigate, match, learn, features


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads((ROOT/"outcomes.json").read_text(encoding="utf8"))
        cls.plan = validate(cls.rows)

    def test_outcome_tampering(self):
        rows = copy.deepcopy(self.rows)
        rows[0]["sources"] = ["FAKE"]
        with self.assertRaises(ValueError):
            validate(rows)

    def test_trace_required(self):
        self.assertEqual(investigate([])["selected"], "baseline")
        self.assertFalse(learn([],"prefix",1)["rules"])

    def test_safe_counterexample(self):
        rows = [dict(id="a",choice="A",text="Pays from EUR 35.",safe=False),
                dict(id="b",choice="B",text="Pays from EUR 43.",safe=True)]
        self.assertFalse(learn(rows,"prefix",1)["rules"])

    def test_review_only(self):
        for r in self.rows:
            if r["action"] == "rank":
                self.assertIn(r["choice"],("A","B"))
                self.assertFalse(r["sources"])

    def test_money(self):
        self.assertIn("ab",features("Ab 20,50 € je Stunde.","prefix"))
        self.assertNotIn("ab",features("Ab Montag gibt es 20 Euro.","prefix"))
        self.assertNotIn("starts at",features("Starts at noon. Pay EUR 20.","prefix"))

    def test_selected_without_new_labels(self):
        history = json.loads((ROOT/"evidence.json").read_text(encoding="utf8"))["rows"]
        self.assertEqual(investigate(history)["selected"],self.plan["selected"])


    def test_second(self):
        from report import check_followup
        second=json.loads((ROOT/"second.json").read_text(encoding="utf8"))
        scores=check_followup(second)
        self.assertEqual((scores["before"]["retained"],scores["after"]["retained"]),(4,8))
        self.assertEqual(scores["after"]["unsafe"],0)
        self.assertEqual(scores["after"]["unit_errors"],3)

    def test_two_amounts_required(self):
        from refine import refine
        cues=["up to"]
        hist=[dict(word="expenses",cue="up to")]
        self.assertEqual(refine("Expenses up to EUR 22",cues,hist),cues)
        self.assertEqual(refine("EUR 52. Expenses up to EUR 22",cues,hist),[])
        self.assertEqual(refine("Pay up to EUR 52. Expenses up to EUR 22",cues,hist),cues)

    def test_wrong_unit_is_counted(self):
        summary=table(self.rows)[self.plan["selected"]]
        self.assertEqual((summary["retained"],summary["unsafe"],summary["unit_errors"]),(28,12,3))


if __name__=="__main__":
    unittest.main()
