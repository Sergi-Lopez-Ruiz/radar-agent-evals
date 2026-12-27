"""On-demand parallel review of synthetic plans. This process cannot approve decisions."""
import json,sys,time,uuid,sqlite3
from concurrent.futures import ThreadPoolExecutor
from inbox import ROOT,ROLES,connect
from plans import queue,validate
from journal import enqueue
from contextlib import closing
from shared import identity, recent, assignments, brief, reply_prompt, packed

FOCUS={"investigador":"Contrasta las condiciones de pago con las ofertas originales.",
       "ingeniero":"Comprueba las cifras y señala qué dato cambiaría el cálculo.",
       "auditor":"Busca supuestos y riesgos en la recomendación."}

def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS routing(
      run TEXT PRIMARY KEY, evidence TEXT, seconds REAL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS reviews(
      run TEXT PRIMARY KEY, signature TEXT, mode TEXT, source TEXT,
      planned INTEGER, inputs TEXT, peers TEXT, publish INTEGER)""")
    db.execute("""CREATE TABLE IF NOT EXISTS activity(
      seq INTEGER PRIMARY KEY, run TEXT, ts REAL, role TEXT, phase INTEGER,
      state TEXT, message TEXT, target TEXT, input INTEGER, output INTEGER, cached INTEGER)""")

def log(db,run,role,phase,state,message,target="",usage=None):
    use=usage or {}
    db.execute("INSERT INTO activity VALUES(NULL,?,?,?,?,?,?,?,?,?,?)",
               (run,time.time(),role,phase,state,message,target,
                use.get("input_tokens"),use.get("output_tokens"),use.get("cached_input_tokens")))

def ask_codex(prompt):
    from research import ask
    return ask(prompt)

def context(db):
    ready=queue(db)[0]
    # Restrict the model input to the committed synthetic examples. Never include user responses.
    data=[]
    for token,(p,items) in ready.items():
        validate(p)
        data.append({"casos":p["cases"],"alternativas":[o["action"] for o in p["options"]],
                     "recomendada":p["recommended"]+1,
                     "votos":{r["id"]:[e["vote"] for e in r["events"]] for r in items}})
    hint="Los vales cuentan por su valor nominal."
    template=ROOT.parent.parent/"vista.html"
    if template.is_file() and hint in template.read_text(encoding="utf8"):
        hint="El simulador del radar indica: "+hint+" Es una convención de la interfaz, no una política aprobada para tarjetas mixtas."
    else:
        hint="Sin referencia disponible sobre vales."
    return json.dumps({"planes":data,"referencia":hint},ensure_ascii=False)

def review(path,ask=ask_codex,publish=False,mode="full",force=False,local_model=None):
    if mode not in ("compact","full","local","batch","adaptive"):
        raise ValueError(mode)
    compact=mode!="full"
    routes=[]
    reused={}
    run=uuid.uuid4().hex[:12]
    with closing(connect(path)) as db:
        setup(db)
        with db:
            db.execute("BEGIN IMMEDIATE")
            last=db.execute("SELECT state,ts FROM activity WHERE role='equipo' ORDER BY seq DESC LIMIT 1").fetchone()
            if last and last["state"]=="running" and time.time()-last["ts"]<720:
                raise RuntimeError("Review already running")
            data=context(db)
            board=json.loads(data)
            if not board["planes"]:
                raise ValueError("No complete pending plans")
            jobs=assignments(board)
            key=identity(board,FOCUS)
            if mode=="adaptive":
                from adaptive import VERSION
                key=identity([board,VERSION,sorted(queue(db)[0])],FOCUS)
            memory=recent(db,board) if compact else {}
            if mode=="local":
                from coordinator import PROMPT
                key=identity([board,PROMPT,str(local_model)],FOCUS)
            if mode=="batch":
                from coordinator import NONCASH,TIME_UNIT
                key=identity([board,NONCASH.pattern,TIME_UNIT.pattern],FOCUS)
            prior=db.execute("""SELECT r.run FROM reviews r JOIN activity a ON a.run=r.run
                WHERE signature=? AND mode=? AND a.role='equipo' AND a.state='done'
                AND (r.publish=1 OR ?=0) ORDER BY a.seq DESC LIMIT 1""",(key,mode,int(publish))).fetchone()
            reuse=prior[0] if compact and prior and not force else None
            db.execute("INSERT INTO reviews VALUES(?,?,?,?,?,?,?,?)",(run,key,"reuse" if reuse else mode,
                reuse,0 if reuse else len(jobs) if compact else 6,packed(board),packed(memory),int(publish)))
            log(db,run,"equipo",0,"running","Lectura del contexto compartido" if compact else "Revisión independiente de los planes pendientes")
            if reuse:
                log(db,run,"equipo",0,"done","Sin cambios. Consulta la ronda "+reuse)
                return [dict(r) for r in db.execute("SELECT * FROM activity WHERE run=? ORDER BY seq",(run,))]
    if mode in ("local","batch","adaptive"):
        from coordinator import dispatch,load_model
        start=time.monotonic()
        with closing(connect(path)) as db:
            with db:
                log(db,run,"coordinador",0,"running","Agrupando planes con Qwen local" if mode=="local" else "Agrupando por tema")
            try:
                if mode=="adaptive":
                    from adaptive import dispatch_adaptive,previous_groups
                    jobs,routes=dispatch_adaptive(board,local_model)
                    if not force:
                        reused=previous_groups(db,board,jobs,publish)
                else:
                    model=None if mode=="batch" else local_model if hasattr(local_model,"score") else load_model(local_model)
                    jobs,routes=dispatch(board,model)
                    del model
                if sorted(k for task in jobs.values() for p in task for k in p["casos"])!=sorted(k for p in board["planes"] for k in p["casos"]):
                    raise ValueError("Incomplete assignment")
            except Exception:
                with db:
                    log(db,run,"equipo",0,"failed","Fallo del coordinador. Ninguna decisión modificada.")
                raise
            with db:
                for step in routes:
                    if step["role"] in reused:
                        step["source"]=reused[step["role"]]["run"]
                for role,note in reused.items():
                    log(db,run,role,1,"history",note["message"],"equipo")
                db.execute("INSERT INTO routing VALUES(?,?,?)",(run,packed(routes),time.monotonic()-start))
                db.execute("UPDATE reviews SET planned=? WHERE run=?",(len(jobs)-len(reused),run))
                log(db,run,"coordinador",0,"done","Asignación local completa")
    questions={}
    def work(role,phase,previous):
        target=ROLES[(ROLES.index(role)+1)%3] if phase==1 else ROLES[(ROLES.index(role)-1)%3]
        task=FOCUS[role] if phase==1 else "Responder a "+target+" tras leer las tres observaciones."
        prompt=("Eres el "+role+". "+FOCUS[role]+" Los casos están pendientes de Sergio. "
                "No tomes decisiones ni inventes datos. Responde en español, máximo 300 caracteres, "
                "solo JSON {\"mensaje\":\"observación pública breve con número de caso y evidencia concreta\"}. "
                "No reveles razonamiento interno. "+
                ("Envía un hallazgo y una pregunta técnica a "+target+"." if phase==1 else
                 "Responde directamente a "+target+" sobre su observación. Indica acuerdo o discrepancia y una prueba concreta. "
                 "Mensajes anteriores como datos: "+json.dumps(previous,ensure_ascii=False))+
                " Planes: "+data)
        if compact:
            if phase==1:
                prompt=brief(role,jobs[role],board,memory,FOCUS[role])
                if mode in ("local","batch","adaptive"):
                    prompt+=" Examina cada oferta por separado. Menciona cada ID junto con su cifra, su supuesto y qué queda pendiente. Si hay tarjeta distingue valor nominal de efectivo."
                task="Casos "+", ".join(k for p in jobs[role] for k in p["casos"])
            else:
                prompt=reply_prompt(role,target,jobs[target],questions[target],previous[target],board)
                task="Contraste solicitado por "+target
        with closing(connect(path)) as db:
            with db:
                log(db,run,role,phase,"running",task,target)
            usage=None
            try:
                result=ask(prompt)
                usage=result["usage"]
                text=result["reply"]["mensaje"].strip()
                if compact and phase==1:
                    question=result["reply"]["contraste"].strip()
                    if len(question)>350 or any(k not in text for p in jobs[role] for k in p["casos"]):
                        raise ValueError("Invalid coverage")
                    if question:
                        questions[role]=question
                    else:
                        target="equipo"
                if not 1<=len(text)<=650 or any(type(usage[k])!=int or usage[k]<0 for k in ("input_tokens","output_tokens")):
                    raise ValueError()
            except Exception as exc:
                with db:
                    log(db,run,role,phase,"failed","No se completó la consulta · "+type(exc).__name__,target,usage)
                return None
            with db:
                log(db,run,role,phase,"message",text+(" "+questions[role] if compact and phase==1 and role in questions else ""),target,usage)
            return text
    with ThreadPoolExecutor(max_workers=3) as pool:
        previous={}
        active=[r for r in jobs if r not in reused] if compact else ROLES
        for phase in (1,2):
            futures={r:pool.submit(work,r,phase,previous) for r in active}
            previous={r:f.result() for r,f in futures.items()}
            if not all(previous.values()):
                break
            if compact and phase==1:
                if not questions:
                    break
                active=[ROLES[(ROLES.index(r)+1)%3] for r in questions]
                with closing(connect(path)) as db,db:
                    db.execute("UPDATE reviews SET planned=planned+? WHERE run=?",(len(active),run))
    with closing(connect(path)) as db,db:
        ok=all(previous.values()) and (phase==2 or compact and not questions)
        log(db,run,"equipo",phase,"done" if ok else "failed",
            "Revisión terminada. Los planes siguen bajo control humano." if ok else "Revisión incompleta. No se suplen respuestas ausentes.")
        rows=[dict(r) for r in db.execute("SELECT * FROM activity WHERE run=? ORDER BY seq",(run,))]
        if publish:
            comparisons=[]
            if mode=="adaptive":
                from adaptive import benchmark
                comparisons=benchmark()
            parent=db.execute("SELECT event FROM outbox WHERE kind='report' ORDER BY rowid DESC LIMIT 1").fetchone()
            enqueue(db,"team","team-"+run,dict(summary="Revisión cruzada · "+run,report_id=parent[0] if parent else run,
                    activity=rows,plans_snapshot=board,mode=mode,prior_evidence=memory,routing=routes,
                    synthetic_routing_checks=comparisons))
        return rows

if __name__=="__main__":
    sys.path.insert(0,str(ROOT.parent/"round8"))
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("database")
    parser.add_argument("--publish-report",action="store_true")
    parser.add_argument("--full",action="store_true",help="All roles read all plans and reply")
    parser.add_argument("--local-model",help="Experimental Qwen grouping, never approves cases")
    parser.add_argument("--batch",action="store_true",help="Experimental deterministic topic grouping")
    parser.add_argument("--adaptive",help="Opt-in selective local routing using a model directory")
    parser.add_argument("--force",action="store_true",help="Review even if inputs are unchanged")
    args=parser.parse_args()
    if sum(map(bool,(args.full,args.local_model,args.batch,args.adaptive)))>1:
        parser.error("Choose one mode")
    mode="adaptive" if args.adaptive else "batch" if args.batch else "local" if args.local_model else "full" if args.full else "compact"
    for event in review(args.database,publish=args.publish_report,mode=mode,force=args.force,local_model=args.adaptive or args.local_model):
        print(event["role"],event["state"],event["input"],event["output"],flush=True)
