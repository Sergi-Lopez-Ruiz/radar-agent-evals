"""Evaluate lead selection. No Codex calls, Sentry upload or user decisions."""
from adaptive import *
from coordinator import ROOT, ROUTE, dispatch
import sys,json

def test(model):
    items=(ROOT/"adaptive_cases.psv").read_text(encoding="utf8").splitlines()
    history=set()
    for path in ("coord_cases.psv","coord_new.psv"):
        history.update(s.split("|",1)[1] for s in (ROOT/path).read_text(encoding="utf8").splitlines())
    rows=[]
    for i,line in enumerate(items):
        gold,text=line.split("|",1)
        if text in history:
            raise ValueError("Repeated probe")
        history.add(text)
        one={"planes":[{"casos":{str(i):text}}]}
        _,[adaptive]=dispatch_adaptive(one,model)
        _,[batch]=dispatch(one)
        if NONCASH.search(text):
            prior=dict(role="auditor",tokens=0)
        elif adaptive["via"]=="Qwen":
            prior=adaptive
        else:
            prior=score(model,text)
        rows.append(dict(text=text,gold=ROUTE[gold],batch=batch,prior=prior,adaptive=adaptive))
        print(i+1,flush=True)
    return rows

if __name__=="__main__":
    path=ROOT/"adaptive_results.json"
    if len(sys.argv)>1:
        if path.exists():
            raise ValueError("Archived results already exist")
        rows=test(load_model(sys.argv[1]))
        with path.open("x",encoding="utf8") as f:
            json.dump(rows,f,ensure_ascii=False,indent=2)
    rows=json.loads(path.read_text(encoding="utf8"))
    for name in ("batch","prior","adaptive"):
        print(name,sum(r["gold"]==r[name]["role"] for r in rows),
              sum(r[name]["tokens"]>0 for r in rows),sum(r[name]["tokens"] for r in rows))
    for i,r in enumerate(rows,1):
        if r["gold"]!=r["adaptive"]["role"]:
            print(i,r["gold"],r["adaptive"]["role"],r["adaptive"]["via"])
