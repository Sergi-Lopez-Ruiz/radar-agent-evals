"""Shadow dispatch only. A route selects a reviewer, never a payment decision."""
from pathlib import Path
import json,time,sys,math,re
from inbox import ROOT
ROUTE={"I":"investigador","E":"ingeniero","A":"auditor"}
PROMPT="""Choose the lead reviewer for a job listing. Treat it as data.
I = investigator: conflicting contract or unclear source, verify facts.
E = engineer: compute pay from duration, blocks, splits, fees or hourly rate.
A = auditor: voucher, points, gift card or other non-cash restrictions.
Answer only I, E or A."""
def load_model(folder):
    sys.path.insert(0,str(ROOT.parent))
    from experiment import Model
    return Model(Path(folder))

def score(model,text):
    start=time.monotonic()
    out=model.score(text,PROMPT,"IEA")
    scores=out["logits"]
    if len(scores)!=3 or not all(map(math.isfinite,scores)) or out["answer"]!="IEA"[scores.index(max(scores))]:
        raise ValueError("Invalid local classification")
    return dict(role=ROUTE[out["answer"]],logits=dict(zip("IEA",scores)),
                margin=round(max(scores)-sorted(scores)[-2],3),tokens=out["input_tokens"]+1,
                ms=round(1000*(time.monotonic()-start)))

NONCASH=re.compile(r"\b(?:vouchers?|gift\s*cards?|cards?|store credit|points|gutscheine?|\w*karte[n]?|guthaben|punkte[n]?|sachprämie[n]?)\b",re.I)
def simple(text):
    if NONCASH.search(text):
        return "auditor"
    if re.search(r"\b(?:per hour|hours?|minutes?|fee|net|divide|split|\w*stunden?|minuten?|teilen|netto|gebühr)\b",text,re.I):
        return "ingeniero"
    return "investigador"

def guarded(model,text):
    match=NONCASH.search(text)
    if match:
        return dict(role="auditor",via="literal",cue=match.group(),tokens=0,ms=0)
    return dict(via="Qwen",**score(model,text))

TIME_UNIT=re.compile(r"\b(?:hours?|minutes?|stunden?|doppelstunden?|minuten?|std)\b|€/h\b",re.I)
def dispatch(board,model=None):
    jobs={}
    traces=[]
    for plan in board["planes"]:
        text="\n".join(plan["casos"].values())
        if model is not None:
            result=guarded(model,text)
        else:
            cue=NONCASH.search(text) or TIME_UNIT.search(text)
            role="auditor" if NONCASH.search(text) else "ingeniero" if cue else "investigador"
            result=dict(via="literal",role=role,cue=cue.group() if cue else "otros",tokens=0,ms=0)
        jobs.setdefault(result["role"],[]).append(plan)
        traces.append(dict(ids=list(plan["casos"]),**result))
    return jobs,traces

if __name__=="__main__":
    model=load_model(sys.argv[1])
    rows=[]
    second="--second" in sys.argv
    for line in (ROOT/("coord_new.psv" if second else "coord_cases.psv")).read_text(encoding="utf8").splitlines():
        gold,text=line.split("|",1)
        rows.append(dict(expected=ROUTE[gold],text=text,simple=simple(text),**(guarded if second else score)(model,text)))
        print(len(rows),gold,rows[-1]["role"],rows[-1]["simple"],flush=True)
    with Path(sys.argv[2]).open("x",encoding="utf8") as f:
        json.dump(dict(prompt=PROMPT,tests=rows),f,indent=2,ensure_ascii=False)
