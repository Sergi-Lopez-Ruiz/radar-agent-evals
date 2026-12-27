"""Independent follow-up for exceptions. One shared classifier call per new listing."""
from run import Model, MODEL, ORIGINAL, sdk, messages, span, load, argparse, os, random, Path
from extract import fixture, check
from investigate import ROOT, match, stats, digest
from refine import refine
import json
import time


def inputs():
    plan,old,_=load()
    policy=plan["candidates"][plan["selected"]]
    exceptions=json.loads((ROOT/"exceptions.json").read_text())
    check(digest(exceptions)=="1122cb6bf23badff5f5fa8970245564e37d1f4c64ca32b622578c86755e9ef36","Changed proposal")
    check(digest((ROOT/"followup.psv").read_text(encoding="utf-8-sig"))==
          "dfd36270774fb61922caf9ba21bc7ebeed3ad5f00f5d959089b322e188a116e4","Changed sample")
    gold={p[k]:dict(pair=i,safe=k=="exact",group=p["group"],unit=p["unit"],language=p["language"])
          for i,p in enumerate(fixture("round7/followup.psv","|"),1) for k in ("exact","uncertain")}
    prior=json.loads((ROOT/"evidence.json").read_text(encoding="utf8"))["rows"]
    check(len(gold)==24 and not set(gold).intersection(old+[r["text"] for r in prior]),"Repeated listing")
    texts=list(gold)
    random.Random(705).shuffle(texts)
    return policy,exceptions,texts,gold


def decide(model,key,text,policy,exceptions):
    sdk.new_trace()
    with span("invoke_agent","Radar-feedback","feedback7",key,**{
            "gen_ai.input.messages":messages("user",text),"radar.mode":"shadow"}) as root:
        with span("execute_tool","review_context","feedback7",key,**{
                "gen_ai.tool.name":"review_context","gen_ai.tool.call.arguments":json.dumps([text])}) as tool:
            before=match(policy,text)
            after=refine(text,before,exceptions)
            ancestors=[e["source"][0] for e in exceptions if e["cue"] in set(before)-set(after)]
            tool.set_attribute("gen_ai.tool.call.result",json.dumps(dict(before=before,after=after,parents=ancestors)))
        with span("chat",MODEL,"feedback7",key,**{
                "gen_ai.request.model":MODEL,"gen_ai.input.messages":messages("user",text),
                "gen_ai.system_instructions":ORIGINAL}) as chat:
            call=model.score(text,ORIGINAL,"ABCD")
            for k,v in {"gen_ai.response.model":MODEL,"gen_ai.usage.input_tokens":call["input_tokens"],
                        "gen_ai.usage.output_tokens":1,"radar.logits":json.dumps(call["logits"]),
                        "gen_ai.output.messages":messages("assistant",call["answer"])}.items():
                chat.set_attribute(k,v)
        action="review" if after else ("rank" if call["answer"] in ("A","B") else "hold")
        root.set_attribute("radar.action",action)
        root.set_attribute("radar.parents",json.dumps(ancestors))
        root.set_attribute("gen_ai.output.messages",messages("assistant",action))
    return dict(id=key,text=text,choice=call["answer"],logits=call["logits"],tokens=call["input_tokens"]+1,
                before=before,after=after,parents=ancestors,action=action)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("model",type=Path)
    parser.add_argument("--out",type=Path,default=ROOT/"new-followup.json")
    parser.add_argument("--send",action="store_true")
    args=parser.parse_args()
    check(not args.out.exists(),"Pick a fresh output")
    policy,exceptions,texts,gold=inputs()
    model=Model(args.model)
    model.score("warmup",ORIGINAL,"ABCD")
    sdk.init(dsn=os.environ["SENTRY_DSN"] if args.send else "", default_integrations=False,
             traces_sample_rate=1.0,auto_session_tracking=False,send_client_reports=False,
             server_name="radar-lab",environment="challenge",release="radar@7.1")
    rows=[decide(model,f"F7-{i:02}",t,policy,exceptions) for i,t in enumerate(texts,1)]
    for row in rows:
        row.update(gold[row["text"]])
    with args.out.open("x",encoding="utf8") as f:
        json.dump(rows,f,indent=2,ensure_ascii=False)
        f.write("\n")
    sdk.flush(timeout=30)


if __name__=="__main__":
    main()
