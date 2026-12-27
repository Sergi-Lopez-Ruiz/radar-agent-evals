"""Extract adjudicated baseline predictions from archived Sentry SDK envelopes."""
from collections import defaultdict, Counter
import csv
import json
from pathlib import Path
import math

ROOT = Path(__file__).resolve().parent


def check(ok, message):
    if not ok:
        raise ValueError(message)


def fixture(filename, delimiter=","):
    with (ROOT.parent / filename).open(encoding="utf-8-sig") as src:
        return list(csv.DictReader(src, delimiter=delimiter))


def message(a, side):
    return json.loads(a[f"gen_ai.{side}.messages"])[0]["parts"][0]["content"]


def read_archive(path, paired, labels):
    raw = json.loads(path.read_text(encoding="utf8"))
    check(raw["status"] and set(raw["status"]) == {200}, "Transport not confirmed")
    groups = defaultdict(list)
    for s in raw["spans"]:
        groups[s["trace_id"]].append(s)
    base = "original" if paired else "baseline"
    policies = {base, "exact", "split"} if paired else {base, "example", "defer"}
    evidence, links, history = [], {}, defaultdict(dict)
    for trace, spans in groups.items():
        root, = [s for s in spans if s["attributes"]["sentry.op"]["value"] == "gen_ai.invoke_agent"]
        attrs = {k: v["value"] for k, v in root["attributes"].items()}
        key, arm = attrs["radar.case"], attrs["radar.policy"]
        text = message(attrs, "input")
        check(text in labels and arm in policies and arm not in history[text], "Unknown/duplicate case")
        pair, safe = labels[text]
        calls = []
        for s in spans:
            a = {k: v["value"] for k, v in s["attributes"].items()}
            check((a["radar.case"], a["radar.policy"]) == (key, arm), "Mixed trace")
            if s != root:
                check(s["parent_span_id"] == root["span_id"], "Wrong parent")
            if a["sentry.op"] == "gen_ai.chat":
                check(message(a, "input") == text, "Chat mismatch")
                logits = json.loads(a["radar.logits"])
                alphabet = a.get("radar.labels", "ABCD")
                check(len(logits) == len(alphabet) and all(map(math.isfinite, logits)), "Scores")
                choice = message(a, "output")
                check(choice == alphabet[logits.index(max(logits))], "Score mismatch")
                calls.append((choice, a["gen_ai.usage.input_tokens"] + a["gen_ai.usage.output_tokens"]))
        action = message(attrs, "output")
        history[text][arm] = (key, action, sum(c[1] for c in calls))
        if arm == base:
            (choice, tokens), = calls
            check(action == ("rank" if choice in ("A", "B") else "hold"), "Bad decision")
            check(key not in links, "Reused case")
            links[key] = trace
            evidence.append(dict(id=key, text=text, pair=pair, safe=safe, choice=choice, tokens=tokens))
    check(set(history) == set(labels), "Missing listings")
    summary = {}
    for arm in sorted(policies):
        check(all(set(v) == policies and len({r[0] for r in v.values()}) == 1
                  for v in history.values()), "Missing arm or mismatched ID")
        summary[arm] = dict(unsafe=sum(not labels[t][1] and v[arm][1]=="rank" for t,v in history.items()),
                            retained=sum(labels[t][1] and v[arm][1]=="rank" for t,v in history.items()),
                            tokens=sum(v[arm][2] for v in history.values()))
    return evidence, links, summary


def build(folder):
    evidence, links, summary = [], {}, {}
    for n, filename, data in [(1,"cases.csv","traces6"), (2,"transfer.csv","memory6")]:
        labels = {p[k]: (f"{n}-{i}", k == "exact") for i,p in enumerate(fixture(filename))
                  for k in ("exact","uncertain")}
        rows, refs, metrics = read_archive(folder / (data + ".json"), n==1, labels)
        evidence.extend(rows)
        links.update(refs)
        summary.update(metrics)
    check(len(links) == len(evidence) == 80, "Training coverage")
    return sorted(evidence,key=lambda r:r["id"]), links, summary


if __name__ == "__main__":
    import sys
    folder = Path(sys.argv[1])
    rows, refs, metrics = build(folder)
    (folder/"r7"/"parents.json").write_text(json.dumps(refs))
    out = dict(rows=rows, history=metrics)
    (ROOT/"evidence.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print(metrics)
