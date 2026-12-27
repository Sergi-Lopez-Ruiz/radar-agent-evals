"""Run one manual investigation. No scheduler, installation or deployment."""
import argparse, os
from pathlib import Path
from research import ROOT, read, save, select, propose, evidence
from sentry_read import collect, fetch
from lab import routes, metrics, qualifies, audit, run

def summarize(folder):
    selection=read(folder/"selection.json")
    evidence(selection,read(folder/"observations.json"))
    proposal=read(folder/"proposal.json")
    results=read(folder/"results.json")
    sample=folder/"blind.psv"
    rows=audit(results,folder/"proposal.json",sample if sample.exists() else ROOT/"blind.psv")
    summary=dict(problem=selection["reply"]["problem"],sources=selection["reply"]["requests"],
                 hypothesis=proposal["reply"]["hypothesis"],changes=dict(prompt=proposal["reply"]["prompt"],
                 patterns=proposal["reply"]["patterns"]),trial="40 synthetic listings, EN/DE",
                 scores={},eligible_for_more_tests=[],regressions={},local_tokens={})
    for k in routes:
        summary["scores"][k]=m=metrics(rows,k)
        if k!="patterns":
            summary["local_tokens"][k]=sum(c[k]["input_tokens"]+1 for c in results["calls"])
        if k=="original":
            continue
        if qualifies(summary["scores"]["original"],m):
            summary["eligible_for_more_tests"].append(k)
        summary["regressions"][k]=[r["text"] for r in rows if
            (r["original"]==r["gold"] and r[k]!=r["gold"]) or
            (r["gold"]=="-" and r["original"] not in ("A","B") and r[k] in ("A","B"))][:5]
    summary["codex_tokens"]={k:selection["usage"][k]+proposal["usage"][k] for k in ("input_tokens","output_tokens")}
    return summary

def investigate(folder,mapping,model,previous):
    memory=summarize(previous)
    folder.mkdir(exist_ok=False)
    select(folder/"selection.json",memory)
    selection=read(folder/"selection.json")
    def lookup(key):
        return fetch(os.environ["SENTRY_ORG"],os.environ["SENTRY_PROJECT_ID"],mapping[key],
                     os.environ["SENTRY_AUTH_TOKEN"])
    obs=collect(selection,lookup)
    save(folder/"observations.json",obs)
    propose(selection,obs,folder/"proposal.json",memory)
    run(model,folder/"proposal.json",folder/"results.json")
    save(folder/"findings.json",summarize(folder))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--live",type=Path,help="New private output directory")
    p.add_argument("--map",type=Path)
    p.add_argument("--model",type=Path)
    p.add_argument("--previous",type=Path,default=ROOT)
    a=p.parse_args()
    if a.live:
        if not (a.map and a.model and all(os.getenv(k) for k in
                ("SENTRY_ORG","SENTRY_PROJECT_ID","SENTRY_AUTH_TOKEN"))):
            p.error("Live run requires private trace map, model directory and Sentry read configuration")
        investigate(a.live,read(a.map),a.model,a.previous)
    import json
    print(json.dumps(summarize(a.live or a.previous),indent=2))
