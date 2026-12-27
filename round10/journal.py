"""Transactional local outbox. Only opt-in delivery of this synthetic experiment."""
from datetime import datetime,timezone
from inbox import ROOT,ROLES,connect,import_round
from plans import queue
from pathlib import Path
import json,uuid,hashlib

def encode(doc):
    return json.dumps(doc,ensure_ascii=False,indent=2,sort_keys=True)

def enqueue(db,kind,ref,data):
    prior=db.execute("SELECT event FROM outbox WHERE ref=?",(ref,)).fetchone()
    if prior:
        return prior[0]
    event=uuid.uuid4().hex
    data.update(event_id=event,kind=kind,created=datetime.now(timezone.utc).isoformat(),
                experiment="Hindsight R10",scope="Casos sintéticos. Sin despliegue ni regla permanente.")
    db.execute("INSERT INTO outbox(event,kind,ref,body) VALUES(?,?,?,?)",(event,kind,ref,encode(data)))
    return event

def report(db):
    ready,waiting,rows=queue(db)
    if not ready:
        return
    with db:
        doc=dict(plans={token:p for token,(p,items) in ready.items()},
                 cases=rows,notes={role:(ROOT/(role+"-note.txt")).read_text(encoding="utf8") for role in ROLES},
                 summary=f"{len(rows)} ofertas · {len(ready)} planes · {sum(r['status']=='pending' for r in rows)} casos pendientes · {sum(r['status']=='agreed' for r in rows)} con consenso",
                 legend="A total fijo, B tarifa horaria, C solo premio, D incierto, ? consulta. Consenso no equivale a acierto.")
        if all(any(t in json.loads(r[0])["plans"] for r in db.execute("SELECT body FROM outbox WHERE kind='report'")) for t in ready):
            return
        return enqueue(db,"report","report-"+hashlib.sha256(encode(doc).encode()).hexdigest(),doc)

def record_decision(db,token,p,items,choice):
    parent=next((r["event"] for r in db.execute("SELECT event,body FROM outbox WHERE kind='report' ORDER BY rowid DESC")
                 if token in json.loads(r["body"])["plans"]),None)
    if not parent:
        raise ValueError("Missing report")
    return enqueue(db,"decision","decision-"+token,dict(report_id=parent,plan_id=token,plan=p,
        cases=items,actor="Responsable del panel local (sin autenticación individual)",
        choice=choice+1,selected=p["options"][choice],recommended=p["recommended"]+1,
        summary=p["pattern"]+" · "+p["options"][choice]["title"]))

def envelope(event,body):
    from sentry_sdk.envelope import Envelope,Item
    d=json.loads(body)
    kind=d["kind"]
    report_id=d.get("report_id",event)
    tags={"hindsight.kind":kind,"hindsight.report":report_id,"hindsight.round":"10"}
    if kind=="decision":
        tags.update({"hindsight.plan":d["plan_id"],"hindsight.choice":str(d["choice"])})
    title="Hindsight R10 · "+("Decisión" if kind=="decision" else "Informe")+" · "+d["summary"]
    data=dict(event_id=event,timestamp=d["created"],level="info",platform="python",
              logger="hindsight.audit",environment="challenge",message=title,
              fingerprint=["hindsight-r10",kind,event],tags=tags,
              extra={"resumen":d["summary"],"alcance":d["scope"],"sha256":hashlib.sha256(body.encode()).hexdigest(),
                     "informe":report_id,"propuestas":[p["pattern"] for p in d.get("plans",{}).values()],
                     "selección":d.get("selected",{}),"recomendación":d.get("recommended","Ver informe adjunto")})
    env=Envelope(headers={"event_id":event})
    env.add_item(Item(encode(data).encode(),type="event",content_type="application/json"))
    env.add_item(Item(body.encode(),type="attachment",filename=f"hindsight-{kind}-{event[:8]}.json",content_type="application/json"))
    return env.serialize()

def sender(file):
    import urllib3
    from sentry_sdk.utils import Dsn
    from sentry_sdk.transport import EndpointType
    auth=Dsn(Path(file).read_text(encoding="utf-8-sig").strip()).to_auth()
    url=auth.get_api_url(EndpointType.ENVELOPE)
    if not url.startswith("https://"):
        raise ValueError("HTTPS required")
    pool=urllib3.PoolManager()
    def send(event,body):
        res=pool.request("POST",url,body=envelope(event,body),redirect=False,retries=False,
            headers={"Content-Type":"application/x-sentry-envelope","X-Sentry-Auth":auth.to_header()},timeout=12)
        return res.status
    return send

def flush(db,send):
    for row in db.execute("SELECT * FROM outbox WHERE sent IS NULL ORDER BY rowid").fetchall():
        try:
            status=send(row["event"],row["body"])
        except Exception as exc:
            status=type(exc).__name__
        ok=isinstance(status,int) and 200<=status<300
        with db:
            db.execute("UPDATE outbox SET attempts=attempts+1,last_status=?,sent=CASE WHEN ? THEN CURRENT_TIMESTAMP ELSE NULL END WHERE event=?",
                       (str(status),ok,row["event"]))

def worker(path,dsn,wake):
    db=connect(path)
    send=sender(dsn)
    while True:
        wake.clear()
        flush(db,send)
        wake.wait(90)

if __name__=="__main__":
    import sys
    db=connect(sys.argv[1])
    import_round(db,1)
    report(db)
    flush(db,sender(sys.argv[2]))
    for r in db.execute("SELECT event,kind,last_status,sent FROM outbox"):
        print(tuple(r))
