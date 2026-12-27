"""Read-only replay of proposal selection and test decisions. Standard library only."""
import json
import sys
from pathlib import Path
from extract import check, fixture
from investigate import ROOT, digest, investigate, match, stats


def validate(rows):
    plan = json.loads((ROOT/"frozen.json").read_text(encoding="utf8"))
    evidence = json.loads((ROOT/"evidence.json").read_text(encoding="utf8"))
    rebuilt = investigate(evidence["rows"])
    rebuilt["training_digest"] = digest(evidence)
    check(rebuilt == plan, "Cannot reproduce the frozen proposals")
    pairs = fixture("round7/holdout.psv","|")
    check(len(rows) == len({r["text"] for r in rows}) == len(pairs)*2 == 64, "Bad sample size")
    check(not {r["text"] for r in rows}.intersection(r["text"] for r in evidence["rows"]), "Overlap")
    for i,r in enumerate(rows,1):
        p = pairs[r["pair"]-1]
        check(r["id"] == f"R7-{i:02}" and r["text"] == p["exact" if r["safe"] else "uncertain"], "Bad pair")
        check(all(r[k] == p[k] for k in ("unit","language","group")), "Bad metadata")
        check(len(r["logits"]) == 4 and r["tokens"]>1 and
              r["choice"] == "ABCD"[r["logits"].index(max(r["logits"]))], "Bad model output")
        check(set(r["hits"]) == set(plan["candidates"]) | {"manual","baseline"}, "Missing policy")
        check(not r["hits"]["baseline"], "Baseline cannot intervene")
        for arm,policy in plan["candidates"].items():
            check(match(policy,r["text"]) == r["hits"][arm], "Changed match")
        arm = plan["selected"]
        source = sorted({case for f in r["hits"][arm] for case in plan["candidates"][arm]["rules"][f]})
        check(source==r["sources"], "Bad antecedent")
        check(r["action"] == ("review" if source else "rank" if r["choice"] in ("A","B") else "hold"),
              "Bad decision")
    return plan


def table(rows):
    return {arm:stats(rows,{r["id"]:r["hits"][arm] for r in rows}) for arm in rows[0]["hits"]}


from refine import refine

def check_followup(rows):
    policy=json.loads((ROOT/"frozen.json").read_text(encoding="utf8"))
    rules=policy["candidates"][policy["selected"]]
    exceptions=json.loads((ROOT/"exceptions.json").read_text())
    fixtures=fixture("round7/followup.psv","|")
    check(digest(exceptions)=="1122cb6bf23badff5f5fa8970245564e37d1f4c64ca32b622578c86755e9ef36","Wrong exceptions")
    check(len(rows)==len(set(r["text"] for r in rows))==24,"Coverage")
    for r in rows:
        t=r["text"]
        p=fixtures[r["pair"]-1]
        check(t==p["exact" if r["safe"] else "uncertain"] and p["unit"]==r["unit"],"Fixture")
        check(r["choice"]=="ABCD"[r["logits"].index(max(r["logits"]))],"Prediction")
        before=match(rules,t)
        after=refine(t,before,exceptions)
        check(r["before"]==before and r["after"]==after,"Context")
        check(r["action"]==("review" if after else "rank" if r["choice"] in ("A","B") else "hold"),"Action")
    return {arm:stats(rows,{r["id"]:r[arm] for r in rows}) for arm in ("before","after")}


if __name__=="__main__":
    data = json.loads((ROOT/"outcomes.json" if len(sys.argv)<2 else
                       Path(sys.argv[1])).read_text(encoding="utf8"))
    plan = validate(data)
    for group in ("all","transfer","novel","scope","en","de"):
        part = [r for r in data if group in ("all",r["group"],r["language"])]
        metrics = table(part)
        for arm in ["baseline","manual",plan["selected"]]:
            print(group,arm,metrics[arm])

    second=json.loads((ROOT/"second.json" if len(sys.argv)<3 else Path(sys.argv[2])).read_text(encoding="utf8"))
    print("Frozen follow-up",check_followup(second))
