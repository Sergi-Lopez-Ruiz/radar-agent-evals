"""Read a local Sentry SDK envelope capture, emitting only the approved synthetic fixture."""
import json
import sys
from pathlib import Path

FIELDS = ("case", "context", "expected", "prediction", "false_income", "top_weight", "logits_ABCD")


def extract(spans):
    matches = []
    for span in spans:
        attrs = {k: v.get("value") for k, v in span["attributes"].items()}
        if (attrs.get("sentry.op") != "gen_ai.chat" or attrs.get("radar.case") != "R5-21"
                or attrs.get("radar.context") != "selected"):
            continue
        data = {"radar." + k: attrs["radar." + k] for k in FIELDS}
        data["radar.logits_ABCD"] = json.loads(data["radar.logits_ABCD"])
        data["selected_text"] = json.loads(attrs["gen_ai.input.messages"])[0]["parts"][0]["content"]
        matches.append(data)
    expected = json.loads(Path(__file__).with_name("incident.json").read_text(encoding="utf-8-sig"))
    if len(matches) != 1 or matches[0] != expected:
        raise ValueError("Expected exactly one matching, reviewed R5-21 span")
    return matches[0]


if __name__ == "__main__":
    raw = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print(json.dumps(extract(raw["spans"]), ensure_ascii=True, indent=2))
