"""Cross-check both literal policies on both cohorts without new model calls."""
from next_trial import HERE, ROOT, summarize, read
from lab import audit, metrics, qualifies, literals
import json

def compare(folder):
    data=audit(read(folder/"results.json"),folder/"proposal.json",folder/"blind.psv")
    for name,path in [("prior",ROOT),("revised",HERE)]:
        patterns=read(path/"proposal.json")["reply"]["patterns"]
        for r in data:
            r[name]=("review" if r["original"] in ("A","B") and literals(r["text"],patterns)
                     else r["original"])
    return data

if __name__=="__main__":
    print(json.dumps(summarize(HERE),indent=2,ensure_ascii=False))
    for folder in (ROOT,HERE):
        print(folder.name)
        rows=compare(folder)
        for k in ("original","prior","revised"):
            m=metrics(rows,k)
            print(k,m,qualifies(metrics(rows,"original"),m))
        for r in sorted(rows,key=lambda x:x["id"]):
            if r["prior"]!=r["revised"]:
                print(r["id"],r["gold"],r["prior"],r["revised"],r["text"])
