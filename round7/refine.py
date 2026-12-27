"""Investigate unnecessary reviews from the last run. No listing can execute code."""
from collections import defaultdict
from investigate import MONEY, digest, ROOT
from extract import check, message
import json
import re


def contexts(text, cue):
    # A one-word left context for each matched cue. Preserve clause boundaries.
    words = re.findall(r"@|[^\W\d_]+|[.!?;]", MONEY.sub(" @ ", text.casefold()))
    target = cue.split()+["@"]
    return [words[i-1] if i else "" for i in range(len(words))
            if words[i:i+len(target)] == target]


def investigate_reviews(spans, labelled):
    cases = {r["id"]:r for r in labelled}
    good, conflicts = defaultdict(set), set()
    seen = set()
    for span in spans:
        a = {k:v["value"] for k,v in span["attributes"].items()}
        if a["sentry.op"] != "gen_ai.invoke_agent":
            continue
        key = a["radar.case"]
        check(key in cases and key not in seen, "Unexpected case")
        seen.add(key)
        row = cases[key]
        text = message(a,"input")
        check(text == row["text"] and a["radar.action"] == row["action"], "Unmatched outcome")
        if a["radar.action"] != "review":
            continue
        for cue in row["hits"][a["radar.proposal"]]:
            for word in contexts(text,cue):
                if not word.isalpha():
                    continue
                if row["safe"]:
                    good[(word,cue)].add(key)
                else:
                    conflicts.add((word,cue))
    check(seen==set(cases), "Incomplete capture")
    return [dict(word=w,cue=c,source=sorted(good[w,c])) for w,c in sorted(good.keys()-conflicts)]


def refine(text, cues, exceptions):
    exceptions = {(e["word"],e["cue"]) for e in exceptions}
    if len(MONEY.findall(text.casefold()))<2:
        return cues
    # A second price is necessary but does not prove which one is base pay.
    result = []
    for cue in cues:
        words = contexts(text,cue)
        if not words or any((w,cue) not in exceptions for w in words):
            result.append(cue)
    return result


if __name__=="__main__":
    import sys
    from pathlib import Path
    spans=json.loads(Path(sys.argv[1]).read_text())["spans"]
    old=json.loads((ROOT/"outcomes.json").read_text(encoding="utf8"))
    proposal=investigate_reviews(spans,old)
    print(proposal,digest(proposal))
    (ROOT/"exceptions.json").write_text(json.dumps(proposal,indent=2)+"\n",encoding="utf8")
    print(digest((ROOT/"followup.psv").read_text(encoding="utf-8-sig")))
