"""Run a shadow trial. No task, review queue or production state is modified."""
import argparse
import hashlib
import json
import os
import random
import sys
import time
from pathlib import Path

from extract import fixture, check
from investigate import ROOT, digest, match

sys.path.insert(0,str(ROOT.parent))
from experiment import Model, MODEL, ORIGINAL, sdk, messages, span
from memory import retrieve

LOCK = "360ed11aa5cf90f4e22694d25bbeb876986ea83aef439efb2946d702df6a3c60"
TEST = "2b5327d51b1a2d0ef76d7f0193e28a130ef429ca398b58da216a0a403fe447e3"


def load():
    proposals = json.loads((ROOT/"frozen.json").read_text(encoding="utf8"))
    evidence = json.loads((ROOT/"evidence.json").read_text(encoding="utf8"))
    check(digest(proposals)==LOCK and digest(evidence)==proposals["training_digest"], "Changed training")
    raw = (ROOT/"holdout.psv").read_text(encoding="utf-8-sig")
    check(hashlib.sha256(raw.encode()).hexdigest()==TEST, "Changed holdout")
    inputs = []
    gold = {}
    for pair, row in enumerate(fixture("round7/holdout.psv","|"),1):
        for field in ("exact","uncertain"):
            text = row[field]
            gold[text] = dict(pair=pair, safe=field=="exact", unit=row["unit"],
                              group=row["group"],language=row["language"])
            inputs.append(text)
    check(len(set(inputs))==len(inputs)==64, "Bad fixture size")
    check(not set(inputs).intersection(r["text"] for r in evidence["rows"]), "Overlap")
    random.Random(704).shuffle(inputs)
    return proposals, inputs, gold


def trial(model, text, key, proposals):
    selected = proposals["selected"]
    policy = proposals["candidates"][selected]
    sdk.new_trace()
    with span("invoke_agent","Radar-shadow","shadow7",key,**{
            "radar.proposal":selected, "radar.mode":"shadow",
            "gen_ai.input.messages":messages("user",text)}) as root:
        with span("execute_tool","review_evidence","shadow7",key,**{
                "gen_ai.tool.name":"review_evidence","gen_ai.tool.call.arguments":json.dumps([text])}) as tool:
            hits = {k:match(p,text) for k,p in proposals["candidates"].items()}
            hits["manual"] = ["R5-21"] if retrieve(text,"R5-21") else []
            hits["baseline"] = []
            sources = sorted({case for f in hits[selected] for case in policy["rules"][f]})
            tool.set_attribute("gen_ai.tool.call.result",json.dumps(dict(cues=hits[selected],sources=sources)))
            tool.set_attribute("radar.candidates",len(proposals["candidates"]))
        with span("chat",MODEL,"shadow7",key,**{
                "gen_ai.request.model":MODEL,"gen_ai.input.messages":messages("user",text),
                "gen_ai.system_instructions":ORIGINAL,"radar.purpose":"counterfactual baseline"}) as chat:
            start=time.perf_counter()
            call=model.score(text,ORIGINAL,"ABCD")
            elapsed=round((time.perf_counter()-start)*1000,2)
            for k,v in {"gen_ai.response.model":MODEL,"gen_ai.usage.input_tokens":call["input_tokens"],
                        "gen_ai.usage.output_tokens":1,"radar.logits":json.dumps(call["logits"]),
                        "gen_ai.output.messages":messages("assistant",call["answer"])}.items():
                chat.set_attribute(k,v)
        action = "review" if hits[selected] else ("rank" if call["answer"] in ("A","B") else "hold")
        root.set_attribute("radar.action",action)
        root.set_attribute("radar.evidence",json.dumps(sources))
        root.set_attribute("gen_ai.output.messages",messages("assistant",action))
    return dict(id=key,text=text,choice=call["answer"],logits=call["logits"],ms=elapsed,
                tokens=call["input_tokens"]+1,hits=hits,sources=sources,action=action)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("model",type=Path)
    parser.add_argument("--out",type=Path,default=ROOT/"rerun.json")
    parser.add_argument("--send",action="store_true")
    args=parser.parse_args()
    check(not args.out.exists(),"Choose a new output file")
    proposals, inputs, gold=load()
    model=Model(args.model)
    model.score("warmup",ORIGINAL,"ABCD")
    sdk.init(dsn=os.environ["SENTRY_DSN"] if args.send else "", default_integrations=False,
             traces_sample_rate=1.0,auto_session_tracking=False,send_client_reports=False,
             server_name="radar-lab",environment="challenge",release="radar@7.0")
    outputs=[]
    for i,text in enumerate(inputs,1):
        outputs.append(trial(model,text,f"R7-{i:02}",proposals))
        if i%16==0:
            print(i,flush=True)
    for result in outputs:
        result.update(gold[result["text"]])
    with args.out.open("x",encoding="utf8") as f:
        json.dump(outputs,f,ensure_ascii=False,indent=2)
        f.write("\n")
    sdk.flush(timeout=30)


if __name__=="__main__":
    main()
