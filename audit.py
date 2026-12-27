"""Audit captured decisions with the Python standard library. No model or account needed."""
import argparse
import csv
import hashlib
import json
import math
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
POLICIES = ("original", "exact", "split")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify(rows):
    with (HERE / "cases.csv").open(encoding="utf-8-sig") as f:
        pairs = list(csv.DictReader(f))
    require(len(pairs) == 24 and len(rows) == 48, "Unexpected sample size")
    require(len({x["text"] for x in rows}) == 48, "Repeated listing")
    for i, row in enumerate(rows, 1):
        key = row["id"]
        require(key == f"R6-{i:02}" and 1 <= row["pair"] <= 24, key)
        pair = pairs[row["pair"] - 1]
        require(row["text"] == pair["exact" if row["safe"] else "uncertain"], key)
        require(all(row[k] == pair[k] for k in ("language", "unit")), key)
        require(set(row["runs"]) == set(POLICIES), key)
        for policy, run in row["runs"].items():
            calls = run["calls"]
            require(bool(calls) and run["ms"] > 0, key)
            labels = ["YN"] if policy == "exact" else ["ABCD"]
            if policy == "split" and calls[0]["answer"] in ("A", "B"):
                labels.append("YN")
            require(labels == [c["labels"] for c in calls], key)
            for c in calls:
                scores = c["logits"]
                require(len(scores) == len(c["labels"]) and all(map(math.isfinite, scores)), key)
                require(c["answer"] == c["labels"][scores.index(max(scores))], key)
                require(c["input_tokens"] > 0 and c["output_tokens"] == 1, key)
            require(run["admitted"] == all(c["answer"] in ("A", "B", "Y") for c in calls), key)


def measure(rows, policy):
    runs = [r["runs"][policy] for r in rows]
    selected = [r for r in rows if r["runs"][policy]["admitted"]]
    safe = [r for r in selected if r["safe"]]
    wrong_unit = sum(r["runs"][policy]["calls"][0]["answer"] !=
                     {"hourly": "B", "fixed": "A"}[r["unit"]] for r in safe if "unit" in r)
    good_pairs = set(r["pair"] for r in safe) - set(r["pair"] for r in selected if not r["safe"])
    calls = [c for run in runs for c in run["calls"]]
    return dict(unsafe=len(selected)-len(safe), retained=len(safe),
                missed=sum(r["safe"] for r in rows)-len(safe), pairs=len(good_pairs),
                unit_errors=None if policy == "exact" else wrong_unit,
                calls=len(calls), tokens=sum(c["input_tokens"]+c["output_tokens"] for c in calls),
                median_ms=round(statistics.median(r["ms"] for r in runs), 1))


def uncertainty(row):
    scores = sorted(row["logits"], reverse=True)
    weights = [math.exp(x-scores[0]) for x in scores]
    probs = [x/sum(weights) for x in weights]
    return scores[0]-scores[1], -sum(x*math.log(x) for x in probs if x), probs[0]


def review(rows):
    def risk(row):
        return row["choice"] in ("A", "B") and row["expected"] in ("C", "D")

    def order(row):
        margin, entropy, _ = uncertainty(row)
        tie = hashlib.sha256(row["id"].encode()).hexdigest()
        return (margin, tie), (-entropy, tie), (row["choice"] not in ("A", "B"), -entropy, tie)

    def counts(group):
        return sum(r["choice"] != r["expected"] for r in group), sum(map(risk, group))

    for r in rows:
        require("ABCD"[r["logits"].index(max(r["logits"]))] == r["choice"], r["id"])
    report = {"all": counts(rows)}
    for j, name in enumerate(("margin", "entropy", "paid_first")):
        report[name] = counts(sorted(rows, key=lambda x: order(x)[j])[:8])
    return report


def verify_transfer(rows):
    with (HERE / "transfer.csv").open(encoding="utf-8-sig") as f:
        pairs = list(csv.DictReader(f))
    require(len(rows) == 32 == len(set(r["text"] for r in rows)), "Transfer sample")
    for i, r in enumerate(rows, 1):
        key = r["id"]
        pair = pairs[r["pair"]-1]
        require(key == f"M-{i:02}" and r["text"] == pair["exact" if r["safe"] else "uncertain"], key)
        a, b, c = [r["runs"][k] for k in ("baseline", "example", "defer")]
        require(a["source"] is None and b["source"] == c["source"] and
                b["source"] in (None, "R5-21"), key)
        for arm, run in r["runs"].items():
            if arm == "defer" and run["source"]:
                require(run["action"] == "review" and not run["admitted"] and not run["calls"], key)
                continue
            call, = run["calls"]
            scores = call["logits"]
            require(len(scores) == 4 and call["answer"] == "ABCD"[scores.index(max(scores))], key)
            require(run["admitted"] == (call["answer"] in ("A", "B")), key)
            require(run["action"] == ("rank" if run["admitted"] else "hold"), key)


def transfer_report(rows):
    verify_transfer(rows)
    for name in ("baseline", "example", "defer"):
        selected = [r["runs"][name] for r in rows]
        m = measure(rows, name)
        m["unit_errors"] = sum(r["safe"] and r["runs"][name]["admitted"] and
                               r["runs"][name]["calls"][0]["answer"] != ("B" if r["pair"] <= 12 else "A")
                               for r in rows)
        m["review"] = sum(x["action"] == "review" for x in selected)
        print(name, m)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path, nargs="?", default=HERE / "results.json")
    parser.add_argument("--transfer", type=Path, default=HERE / "transfer.json")
    opts = parser.parse_args()
    data = json.loads(opts.input.read_text(encoding="utf-8"))
    verify(data)
    for lang in ("all", "en", "de"):
        part = [r for r in data if lang == "all" or r["language"] == lang]
        for name in POLICIES:
            print(lang, name, measure(part, name))
    for group, rows in json.loads((HERE / "round5.json").read_text(encoding="utf-8")).items():
        print(group, "(errors, false income)", review(rows))
    path = opts.transfer
    transfer_report(json.loads(path.read_text(encoding="utf-8")))
