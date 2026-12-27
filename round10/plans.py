"""An escalation is visible as ready only with a complete, case-bound plan."""
from inbox import ROOT, snapshot
from math import sqrt
import json, hashlib

def interval(option):
    sample=option.get("validation")
    if not sample:
        return "IC 95 % de acierto sin estimar"
    n,x=sample["n"],sample["correct"]
    if not (type(n) is type(x) is int and 0<=x<=n and n and sample["independent"] is True and sample["source"].strip()):
        raise ValueError("Invalid reference sample")
    z=1.95996398454
    p=x/n
    mid=(p+z*z/(2*n))/(1+z*z/n)
    half=z*sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return f"IC 95 % de acierto (Wilson) · {max(0,mid-half):.1%} – {min(1,mid+half):.1%} · {x}/{n} · {sample['source']}"

def validate(p):
    for k in ("pattern","finding","why","limit"):
        if not isinstance(p[k],str) or not p[k].strip():
            raise ValueError(k)
    if type(p["recommended"])!=int or p["recommended"] not in range(3) or len(p["options"])!=3:
        raise ValueError("Need three alternatives and one recommendation")
    for option in p["options"]:
        for k in ("title","action","risk"):
            if not isinstance(option[k],str) or not option[k].strip():
                raise ValueError(k)
        interval(option)
    for k in ("title","action"):
        if len({o[k].casefold().strip() for o in p["options"]})!=3:
            raise ValueError("Duplicate alternative")

def queue(db):
    rows=snapshot(db)
    waiting={r["id"]:r for r in rows if r["status"]=="pending"}
    ready={}
    for path in sorted(ROOT.glob("*.plan.json")):
        try:
            raw=path.read_bytes()
            p=json.loads(raw)
            validate(p)
            items=[waiting[k] for k in p["cases"]]
            if not items or any(r["listing"]!=p["cases"][r["id"]] for r in items):
                continue
        except (ValueError,TypeError,KeyError,AttributeError,OSError):
            continue
        token=hashlib.sha256(raw).hexdigest()
        ready[token]=(p,items)
        for r in items:
            del waiting[r["id"]]
    return ready,list(waiting.values()),rows

def choose(db,token,option):
    if option not in ("0","1","2"):
        raise ValueError("Select exactly one option")
    with db:
        db.execute("BEGIN IMMEDIATE")
        p,items=queue(db)[0][token]
        o=p["options"][int(option)]
        response=f"{p['pattern']} · {o['title']} — {o['action']}"
        from journal import record_decision
        record_decision(db,token,p,items,int(option))
        for r in items:
            change=db.execute("UPDATE cases SET status='answered',answer=?,updated=CURRENT_TIMESTAMP WHERE id=? AND status='pending'",(response,r["id"]))
            if change.rowcount!=1:
                raise ValueError("Stale decision")
            db.execute("INSERT INTO decisions(id,answer) VALUES(?,?)",(r["id"],response))
            db.execute("INSERT INTO selected_plans VALUES(?,?,?,?)",(r["id"],token,int(option),json.dumps(p,ensure_ascii=False)))
