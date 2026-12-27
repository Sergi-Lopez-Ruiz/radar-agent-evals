"""Search a bounded space of review-only rules. No imports from the test harness."""
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import re

ROOT = Path(__file__).resolve().parent
MONEY = re.compile(r"(?:€|eur\b|euro\b)\s*\d+(?:[.,]\d+)?|\d+(?:[.,]\d+)?\s*(?:euros?\b|eur\b|€)")
FAMILIES = ("prefix", "local", "anywhere")


def features(text, family):
    out = set()
    for sentence in re.split(r"(?<!\d)[.!?;]|[.!?;](?!\d)", text.casefold()):
        words = re.findall(r"@|[^\W\d_]+|\d+", MONEY.sub(" @ ", sentence))
        for i, word in enumerate(words):
            if word == "@" or word.isnumeric():
                continue
            for n in (1, 2, 3):
                part = words[i:i+n]
                if len(part) != n or "@" in part or any(t.isnumeric() for t in part):
                    break
                if family == "prefix" and words[i+n:i+n+1] != ["@"]:
                    continue
                if family == "local" and "@" not in words[max(0,i-3):i+n+3]:
                    continue
                out.add(" ".join(part))
    return out


def learn(rows, family, support, min_single=0):
    # A safe occurrence vetoes the feature even when the baseline missed it.
    good, bad = set(), defaultdict(list)
    for r in rows:
        fs = features(r["text"], family)
        if r["safe"]:
            good.update(fs)
        elif r["choice"] in ("A","B"):
            for f in fs:
                bad[f].append(r["id"])
    pool = {f: set(ids) for f,ids in bad.items() if f not in good and len(ids)>=support
            and (" " in f or len(f)>=min_single)}
    # Greedy set cover. Deterministic preference for two-word cues on ties.
    rules, covered = {}, set()
    while pool:
        best = min(pool,key=lambda k:(-len(pool[k]-covered),abs(len(k.split())-2),-len(k),k))
        if not pool[best]-covered:
            break
        rules[best] = sorted(pool[best])
        covered.update(pool.pop(best))
    return dict(family=family, support=support, min_single=min_single, rules=rules)


def match(policy, text):
    hits = features(text,policy["family"]).intersection(policy["rules"])
    return sorted(hits,key=lambda k:(-len(policy["rules"][k]),k))


def stats(rows, flags):
    mistakes, affected = set(), set()
    counts = dict(unsafe=0, retained=0, reviews=0, tokens=0, unit_errors=0, safe_reviews=0)
    for r in rows:
        review = bool(flags[r["id"]])
        admitted = not review and r["choice"] in ("A","B")
        counts["reviews"] += review
        counts["safe_reviews"] += review and r["safe"]
        counts["unsafe"] += admitted and not r["safe"]
        counts["retained"] += admitted and r["safe"]
        counts["tokens"] += 0 if review else r["tokens"]
        if r["safe"] and admitted and "unit" in r:
            counts["unit_errors"] += r["choice"] != {"fixed":"A","hourly":"B"}[r["unit"]]
        affected.add(r["pair"])
        if admitted != r["safe"]:
            mistakes.add(r["pair"])
    return dict(**counts, pairs=len(affected-mistakes))


def investigate(rows):
    folds = sorted({r["pair"] for r in rows})
    candidates = {}
    diagnostics = []
    def test(family, support, threshold):
        flags = {}
        for pair in folds:
            fitted = learn([r for r in rows if r["pair"]!=pair],family,support,threshold)
            for r in rows:
                if r["pair"] == pair:
                    flags[r["id"]] = match(fitted,r["text"])
                    if r["safe"] and flags[r["id"]] and threshold==0:
                        diagnostics.append(dict(case=r["id"],family=family,cues=flags[r["id"]]))
        fitted = learn(rows,family,support,threshold)
        key = f"{family}-{support}" + (f"-len{threshold}" if threshold else "")
        candidates[key] = dict(**fitted, validation=stats(rows,flags))
    for family in FAMILIES:
        for support in (1,2,3):
            test(family, support, 0)
    # Refinement after the first historical replay. Protect against isolated short words.
    if any(len(cue.split())==1 for error in diagnostics for cue in error["cues"]):
        for threshold in (3,5,100):
            for support in (1,2):
                test("prefix",support,threshold)
    baseline = stats(rows, {r["id"]:False for r in rows})
    eligible = [k for k,p in candidates.items() if p["validation"]["retained"]==baseline["retained"]
                and p["validation"]["unsafe"]<baseline["unsafe"]]
    def order(k):
        p = candidates[k]
        m = p["validation"]
        return m["unsafe"], m["reviews"], len(p["rules"]), k
    return dict(selected=min(eligible,key=order) if eligible else "baseline", baseline=baseline,
                candidates=candidates, diagnostics=diagnostics, status="experimental_only")


def digest(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()


if __name__ == "__main__":
    evidence = json.loads((ROOT/"evidence.json").read_text(encoding="utf8"))
    report = investigate(evidence["rows"])
    report["training_digest"] = digest(evidence)
    payload = json.dumps(report,indent=2,ensure_ascii=False)+"\n"
    target = ROOT/"frozen.json"
    if target.exists() and json.loads(target.read_text(encoding="utf8")) != report:
        raise ValueError("Create a new round for changed proposals")
    target.write_text(payload,encoding="utf8")
    print(report["selected"],digest(report))
    for k,v in report["candidates"].items():
        print(k,v["validation"],len(v["rules"]))
        if k==report["selected"]:
            print(v["rules"])
