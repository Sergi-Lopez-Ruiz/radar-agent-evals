"""Assign an entire plan once. No choice or rule can be approved here."""
import re
from coordinator import score,load_model,NONCASH,TIME_UNIT,PROMPT
from shared import packed

CONFLICT=re.compile(r"\b(?:conflict\w*|contradict\w*|disagree\w*|supersed\w*|inconsistent|which (?:applies|controls|terms)|widerspr\w*|abweich\w*|welche\w* (?:gilt|angabe|aussage|zusage)|verbindlich)\b",re.I)
BENEFIT=re.compile(r"\b(?:gift[ -]?cards?|(?:store|shopping|travel|platform) credit|vouchers?|reward points|points? (?:only|redeemable)|miles|tokens?|gutschein\w*|\w*geschenkkarte[n]?|\w*prepaidkarte[n]?|guthaben|\w*punkte[n]?|\w*meilen|einlös\w*|einkaufscode\w*)\b|(?:[€£$]\s*\d+|\d+\s*(?:€|Euro))\s*(?:in |auf |as )?(?:cards?|\w*karte)\b",re.I)
MATH=re.compile(r"\b(?:prorat\w*|evenly|equally|net pay|deduct\w*|calculate|convert|geteilt|aufteilen|gleichmäßig\w*|verteil\w*|berechne\w*|netto|brutto)\b",re.I)
MONEY=re.compile(r"\d\s*(?:€|eur|usd|gbp|£|\$)|[€£$]\s*\d",re.I)
SOURCE=re.compile(r"\b(?:contract|appendix|advert|email|policy|terms|amendment|anzeige|vertrag|anhang|bestätigung|ausschreibung|vereinbarung)\b",re.I)
VERSION=["adaptive-1",PROMPT,*[r.pattern for r in (CONFLICT,BENEFIT,MATH,MONEY,SOURCE,TIME_UNIT)]]

def benchmark():
    import json
    from inbox import ROOT
    output=[]
    seen=set()
    for file in ("adaptive_results.json","contrast.json"):
        rows=json.loads((ROOT/file).read_text(encoding="utf8"))
        for r in rows:
            if r["text"] in seen:
                raise ValueError("Repeated probe")
            seen.add(r["text"])
        session={"n":len(rows)}
        for route in ("prior","adaptive"):
            session[route]={"correct":sum(r[route]["role"]==r["gold"] for r in rows),
                            "calls":sum(r[route]["tokens"]>0 for r in rows),
                            "tokens":sum(r[route]["tokens"] for r in rows)}
        output.append(session)
    return output

def direct(text):
    if conflict:=CONFLICT.search(text):
        return "investigador",conflict.group()
    if benefit:=BENEFIT.search(text):
        return "auditor",benefit.group()
    if SOURCE.search(text):
        return None
    math=MATH.search(text) or TIME_UNIT.search(text)
    if math and MONEY.search(text):
        return "ingeniero",math.group()
    return None

def dispatch_adaptive(board,model_path):
    jobs,traces={},[]
    model=None
    for p in board["planes"]:
        texts=list(p["casos"].values())
        cues=[direct(t) for t in texts]
        if all(cues) and len({c[0] for c in cues})==1:
            role=cues[0][0]
            result=dict(role=role,via="literal",cue=" · ".join(dict.fromkeys(c[1] for c in cues)),tokens=0,ms=0)
        else:
            if model is None:
                model=model_path if hasattr(model_path,"score") else load_model(model_path)
            result=dict(via="Qwen",**score(model,"\n".join(texts)))
        jobs.setdefault(result["role"],[]).append(p)
        traces.append(dict(ids=list(p["casos"]),**result))
    return jobs,traces

def previous_groups(db,board,jobs,publish):
    """Reuse only an entire equivalent specialist brief, without pending peer questions."""
    reused={}
    sql="""SELECT r.run,r.inputs,r.mode,r.signature,t.evidence FROM reviews r
            JOIN routing t ON t.run=r.run JOIN activity a ON a.run=r.run
            WHERE r.mode IN ('adaptive','batch','local') AND a.role='equipo' AND a.state='done'
            AND (r.publish=1 OR ?=0) ORDER BY a.seq DESC LIMIT 50"""
    import json
    for row in db.execute(sql,(int(publish),)):
        prior=json.loads(row["inputs"])
        if prior["referencia"]!=board["referencia"]:
            continue
        routes=json.loads(row["evidence"])
        for role,plans in jobs.items():
            if role in reused:
                continue
            ids=[r["ids"] for r in routes if r["role"]==role]
            same=[p for p in prior["planes"] if any(set(p["casos"])==set(group) for group in ids)]
            if not same or packed(same)!=packed(plans):
                continue
            if publish:
                # The underlying signed-off question text must also match the source report.
                from plans import queue
                current={k for k,(p,_) in queue(db)[0].items() if any(p["cases"]==plan["casos"] for plan in plans)}
                report=db.execute("""SELECT b.body FROM outbox a JOIN outbox b ON
                    json_extract(a.body,'$.report_id')=b.event WHERE a.ref=? AND b.kind='report'""",
                    ("team-"+row["run"],)).fetchone()
                if not report or len(current)!=len(plans) or not current.issubset(json.loads(report[0])["plans"]):
                    continue
            notes=db.execute("""SELECT message FROM activity WHERE run=? AND role=? AND phase=1
                                AND state='message' AND target='equipo'""",(row["run"],role)).fetchall()
            if len(notes)==1 and all(re.search(r"(?<!\d)"+re.escape(k)+r"(?!\d)",notes[0][0]) for p in plans for k in p["casos"]):
                reused[role]=dict(run=row["run"],message=notes[0][0])
    return reused
