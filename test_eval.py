"""Regression tests. The stored results can be checked without ONNX or Sentry."""
import json
import unittest
from audit import HERE, measure, verify, verify_transfer, review, uncertainty
from extract_incident import extract


def read(name):
    return json.loads((HERE / name).read_text(encoding="utf-8-sig"))


class TestArchive(unittest.TestCase):
    def test_paired(self):
        rows = read("results.json")
        verify(rows)
        for policy, expected in zip(("original", "exact", "split"), [(19, 22), (22, 24), (18, 22)]):
            m = measure(rows, policy)
            self.assertEqual((m["unsafe"], m["retained"]), expected)

    def test_changed_prediction_fails(self):
        rows = read("results.json")
        rows[0]["runs"]["original"]["admitted"] ^= True
        with self.assertRaises(ValueError):
            verify(rows)

    def test_prior_round(self):
        data = read("round5.json")
        self.assertEqual(review(data["exploration"])["entropy"], (8, 3))
        self.assertEqual(review(data["validation"])["entropy"], (6, 2))
        r, = [r for r in data["validation"] if r["id"] == "R5-21"]
        self.assertAlmostEqual(uncertainty(r)[2], read("incident.json")["radar.top_weight"])

    def test_feedback(self):
        rows = read("transfer.json")
        verify_transfer(rows)
        old = {r["text"] for r in read("results.json")}
        self.assertTrue(all(r["text"] not in old for r in rows))

    def test_unknown_incident_rejected(self):
        with self.assertRaises(ValueError):
            extract([{"attributes": {}}])

    def test_trigger(self):
        try:
            from memory import retrieve, load_incident
        except ModuleNotFoundError as ex:
            self.skipTest(f"Install requirements for {ex.name}")
        source = load_incident()
        self.assertIsNone(retrieve("Pay starts at EUR 23 per hour.", None))
        self.assertIsNone(retrieve("Work starts at 9 and pays EUR 23 per hour.", source))
        self.assertEqual(retrieve("Ab 25 Euro je Stunde.", source), source)
        self.assertIsNone(retrieve("Ab 25 Euro für das ganze Projekt.", source))


if __name__ == "__main__":
    unittest.main()
