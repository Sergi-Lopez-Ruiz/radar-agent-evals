"""Shadow evaluation only. Never execute proposal text as code."""
import csv, hashlib, random, re, sys, math
from research import ROOT, OLD, read, save, validate, history
from pathlib import Path
sys.path.insert(0,str(OLD))
from investigate import match, MONEY
from refine import refine

frozen=read(OLD/"frozen.json")
policy=frozen["candidates"][frozen["selected"]]
exceptions=read(OLD/"exceptions.json")
routes=("original","prompt","patterns")

def literals(text,patterns):
    s=MONEY.sub(" @ ",text.casefold())
    tokens=re.findall(r"@|\d+(?:[.,]\d+)?|[^\W\d_]+|[^\w\s]",s)
    normalized=["#" if t[0].isdigit() else "-" if t in "–—−" else t for t in tokens]
    sentence=" "+" ".join(normalized)+" "
    return [p for p in patterns if " "+p+" " in sentence]

def cases(sample=ROOT/"blind.psv"):
    with sample.open(encoding="utf8") as f:
        rows=[dict(id=f"T{i:02}-{field[0]}",text=r[field],lang=r["language"],unit=r["unit"],
                   gold=r["unit"] if field=="exact" else "-")
              for i,r in enumerate(csv.DictReader(f,delimiter="|"),1) for field in ("exact","uncertain")]
    old={r["text"] for r in history().values()}|{r["text"] for r in read(OLD/"evidence.json")["rows"]}
    if sample.resolve()!=(ROOT/"blind.psv").resolve():
        old.update(r["text"] for r in cases())
    if len(rows)!=40 or len({r["text"] for r in rows}-old)!=40:
        raise ValueError("Invalid sample")
    random.Random(801).shuffle(rows)
    return rows

def stamp(path):
    return hashlib.sha256(path.read_text(encoding="utf8").encode()).hexdigest()

def run(model_path,proposal,out,sample=ROOT/"blind.psv"):
    sys.path.insert(0,str(ROOT.parent))
    from experiment import Model, ORIGINAL
    p=read(proposal)["reply"]
    validate(p)
    model=Model(model_path)
    rows=[]
    for r in cases(sample):
        rows.append({k:model.score(r["text"],prompt,"ABCD") for k,prompt in
                     [("original",ORIGINAL),("prompt",p["prompt"])]})
    save(out,dict(sample=stamp(sample),proposal=stamp(proposal),calls=rows))

def decision(call):
    scores=call["logits"]
    if (len(scores)!=4 or not all(map(math.isfinite,scores)) or call["labels"]!="ABCD"
        or call["answer"]!="ABCD"[scores.index(max(scores))]):
        raise ValueError("Bad model result")
    return call["answer"] if call["answer"] in "AB" else "hold"

def audit(result,proposal,sample=ROOT/"blind.psv"):
    if result["sample"]!=stamp(sample) or result["proposal"]!=stamp(proposal):
        raise ValueError("Changed inputs")
    p=read(proposal)["reply"]
    validate(p)
    rows=cases(sample)
    for r,c in zip(rows,result["calls"],strict=True):
        text=r["text"]
        r["guard"]=refine(text,match(policy,text),exceptions)
        for k in ("original","prompt"):
            d=decision(c[k])
            r[k]="review" if r["guard"] else d
        r["hits"]=literals(text,p["patterns"]) if r["original"] in ("A","B") else []
        r["patterns"]="review" if r["hits"] else r["original"]
    return rows

def metrics(rows,k):
    return dict(unsafe=sum(r["gold"]=="-" and r[k] in ("A","B") for r in rows),
                correct=sum(r[k]==r["gold"] for r in rows),
                wrong=sum(r["gold"]!="-" and r[k] in ("A","B") and r[k]!=r["gold"] for r in rows),
                reviews=sum(r[k]=="review" for r in rows),
                new_unsafe=sum(r["gold"]=="-" and r["original"] not in ("A","B") and r[k] in ("A","B") for r in rows))

def qualifies(a,b):
    return (b["unsafe"]<a["unsafe"] and b["correct"]>=a["correct"] and b["wrong"]<=a["wrong"]
            and b["reviews"]<=a["reviews"]+4 and not b["new_unsafe"])

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--model",type=Path)
    parser.add_argument("--sample",type=Path,default=ROOT/"blind.psv")
    parser.add_argument("--proposal",type=Path,default=ROOT/"proposal.json")
    parser.add_argument("--results",type=Path,default=ROOT/"results.json")
    a=parser.parse_args()
    if a.model:
        if a.results.exists():
            parser.error("Choose an unused results file")
        run(a.model,a.proposal,a.results,a.sample)
    data=read(a.results)
    records=audit(data,a.proposal,a.sample)
    for k in routes:
        m=metrics(records,k)
        print(k,m,"advance",qualifies(metrics(records,"original"),m))
    for k in routes[:2]:
        print(k,"tokens",sum(c[k]["input_tokens"]+1 for c in data["calls"]))
    for r in sorted(records,key=lambda r:r["id"]):
        if len({r[k] for k in routes})>1:
            print(r["id"],r["gold"],*[r[k] for k in routes],r["hits"])
