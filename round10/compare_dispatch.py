"""Audit archived routing and optional local measurements. Never make a model call."""
import json,sqlite3,sys
from pathlib import Path
from coordinator import ROOT,dispatch

def scores():
    first,second=[json.loads((ROOT/name).read_text(encoding="utf8"))["tests"]
                  for name in ("coord_eval.json","coord_second.json")]
    if len({r["text"] for r in first+second})!=36:
        raise ValueError("Check fixture overlap")
    for group,filename in [(first,"coord_cases.psv"),(second,"coord_new.psv")]:
        from coordinator import ROUTE
        for row,line in zip(group,(ROOT/filename).read_text(encoding="utf8").splitlines(),strict=True):
            label,text=line.split("|",1)
            if row["text"]!=text or row["expected"]!=ROUTE[label]:
                raise ValueError("Reference mismatch")
            if "logits" in row and row["role"]!=ROUTE[max(row["logits"],key=row["logits"].get)]:
                raise ValueError("Winning logit mismatch")
    _,routes=dispatch({"planes":[{"casos":{str(i):r["text"]}} for i,r in enumerate(second)]})
    return dict(first_raw=sum(r["role"]==r["expected"] for r in first),
                second_guarded=sum(r["role"]==r["expected"] for r in second),
                second_simple=sum(r["simple"]==r["expected"] for r in second),
                second_posthoc=sum(r["expected"]==route["role"] for r,route in zip(second,routes,strict=True)))

if __name__=="__main__":
    print(scores())
    if len(sys.argv)>1:
        db=sqlite3.connect(Path(sys.argv[1]).resolve().as_uri()+"?mode=ro",uri=True)
        for row in db.execute("""SELECT coalesce(r.mode,'full'),a.run,count(a.input),sum(a.input+a.output),
                round(max(a.ts)-min(a.ts),2),max(CASE WHEN a.role='equipo' AND a.state='done' THEN 1 ELSE 0 END)
                FROM activity a LEFT JOIN reviews r USING(run) GROUP BY a.run ORDER BY min(a.seq)"""):
            print(*row)
        db.close()
