"""Read-only, same-origin live view of metered reviews."""
from html import escape as h
import time,base64,json
from datetime import datetime
from inbox import ROOT,ROLES
from team import FOCUS
from plans import queue

def clock(ts):
    return datetime.fromtimestamp(ts).strftime("%H:%M:%S")

def num(n):
    return f"{n:,}".replace(",",".")

def usage(rows):
    return sum((r["input"] or 0)+(r["output"] or 0) for r in rows)

def fragment(db,selected="",role="",site=""):
    ready,waiting,cases=queue(db)
    runs=db.execute("SELECT run,ts FROM activity WHERE role='equipo' AND state='running' ORDER BY seq DESC").fetchall()
    key=selected or (runs[0]["run"] if runs else "")
    meta=db.execute("SELECT * FROM reviews WHERE run=?",(key,)).fetchone()
    mode=meta["mode"] if meta else "full"
    planned=meta["planned"] if meta else 6
    title={"full":"Completa","compact":"Contexto compartido","reuse":"Sin cambios","local":"Coordinador local · Prueba","batch":"Por temas · Prueba","adaptive":"Adaptativa · Prueba"}[mode]
    source=meta["source"] if mode=="reuse" else key
    events=[dict(r) for r in db.execute("SELECT * FROM activity WHERE run=? ORDER BY seq",(key,))]
    last=events[-1] if events else None
    status="Sin rondas" if not last else ("Finalizada" if last["state"]=="done" else
            "Incompleta" if last["state"]=="failed" and last["role"]=="equipo" else
            "Sin señal" if time.time()-last["ts"]>330 else "En curso")
    calls=[r for r in events if r["input"] is not None]
    date=datetime.fromtimestamp(events[0]["ts"]).strftime("%d/%m/%Y · %H:%M:%S") if events else ""
    msg=[r for r in events if r["state"]=="message"]
    if mode=="reuse":
        events=[dict(r) for r in db.execute("SELECT * FROM activity WHERE run=? ORDER BY seq",(source,))]
        status="Reutilizada"
    elapsed=(last["ts"] if status!="En curso" else time.time())-events[0]["ts"] if events and mode!="reuse" else 0
    body=f"""<div class="hero"><small>HINDSIGHT &nbsp; / &nbsp; {('HISTORIAL' if selected else 'ÚLTIMA RONDA')}</small>
    <h1>Equipo de agentes</h1><p>{title} · {status} &nbsp; · &nbsp; {date} · {elapsed:.1f} s</p></div>
    <div class="meters"><div><small>Llamadas medidas</small><strong>{f'{len(calls)} / {planned}' if planned else '0'}</strong></div>
    <div><small>Tokens de Codex</small><strong>{num(usage(calls)) if calls or not planned else '—'}</strong></div>
    <div><small>Mensajes</small><strong>{len(msg)}</strong></div><a href="/"><small>Planes pendientes hoy ↗</small><strong>{len(ready)}</strong></a></div>"""
    if mode=="reuse":
        body+=f'<p class="audit">Sin consumo nuevo. Se muestran los mensajes de la <a href="/equipo?run={h(source)}">ronda {h(source[:6])}</a>.</p>'
    if mode in ("local","batch","adaptive"):
        trace=db.execute("SELECT * FROM routing WHERE run=?",(key,)).fetchone()
        if trace:
            routing=json.loads(trace["evidence"])
            body+=f'<div class="audit"><b>Reparto experimental · {trace["seconds"]:.1f} s</b> · {num(sum(r["tokens"] for r in routing))} tokens locales, aparte de Codex'
            for step in routing:
                reason=("Qwen · margen %.2f"%step["margin"] if step["via"]=="Qwen" else "Filtro · "+step["cue"])
                origin=step.get("source")
                link=f' · <a href="/equipo?run={h(origin)}">Revisión previa ↗</a>' if origin else ""
                body+=f'<br>{h(", ".join(step["ids"]))} → {h(step["role"])} · {h(reason)}{link}'
            body+='</div>'
        else:
            body+='<p>Esperando el reparto local.</p>'
    if mode=="adaptive":
        saved=sum(r["state"]=="history" for r in events)
        body+=f'<p class="audit">{saved} revisiones reutilizadas · {len(calls)} consultas nuevas medidas. Las opiniones anteriores se muestran con el caso y la ronda de origen. Ninguna decisión se aplica automáticamente.</p>'
        from adaptive import benchmark
        try:
            checks=benchmark()
        except (ValueError,OSError):
            checks=[]
        if checks:
            body+='<details><summary>Pruebas del reparto · 42 ejemplos sintéticos</summary>'
            for check in checks:
                a,b=check["adaptive"],check["prior"]
                body+=f'<p>{check["n"]} casos · Adaptativo {a["correct"]} aciertos y {a["calls"]} consultas a Qwen. Coordinador anterior {b["correct"]} aciertos y {b["calls"]} consultas.</p>'
            body+='<p>Se evalúa la elección del especialista. Estas cifras no miden el acierto del pago ni el ahorro en Codex.</p></details>'
    if mode in ("compact","local","batch"):
        memory=json.loads(meta["peers"])
        body+=f'<div class="audit">Contexto común · {len(memory)} casos con antecedentes · Las réplicas se solicitan solo si hay una duda técnica nueva.</div>'
        if status=="Finalizada":
            plans=json.loads(meta["inputs"])["planes"]
            for record in db.execute("SELECT body FROM outbox WHERE kind='team' ORDER BY rowid DESC LIMIT 50"):
                old=json.loads(record[0])
                prior=old["plans_snapshot"]
                rows=old["activity"]
                target="compact" if mode!="compact" else "full"
                if (old.get("mode","full")!=target or rows[-1]["state"]!="done" or not usage(rows)
                    or (prior if isinstance(prior,list) else prior["planes"])!=plans):
                    continue
                diff=100*(usage(calls)/usage(rows)-1)
                label="compacta" if mode!="compact" else "completa"
                body+=f'<p class="cost"><b>{diff:+.1f} % de tokens de Codex</b> frente a la <a href="/equipo?run={h(rows[0]["run"])}">ronda {label} de {num(usage(rows))} tokens</a> con los mismos casos.</p>'
                break
    body+='<div class="people">'
    for name in ROLES:
        rows=[e for e in events if e["role"]==name]
        tail=rows[-1] if rows else None
        active=tail and tail["state"]=="running" and status=="En curso"
        label=("En espera" if not tail else ("Investigando" if tail["phase"]==1 else "Contrastando") if active else
               "Error" if tail["state"]=="failed" else "Sin señal" if tail["state"]=="running" else
               "Completado" if tail["phase"]==2 else "Análisis enviado")
        measured=[r for r in rows if r["input"] is not None]
        count=num(usage(rows))+" tokens" if measured else "Sin medición"
        progress=f"{len(measured)}/2 llamadas" if mode=="full" else f"{len(measured)} llamada"+("s" if len(measured)!=1 else "")
        if mode!="full" and status in ("Finalizada","Reutilizada"):
            label="Completado" if tail else "Sin tarea"
        if mode=="reuse":
            label,count,progress="Historial","0 tokens nuevos","reutilizado"
        elif tail and tail["state"]=="history":
            label,count,progress="Reutilizado","0 tokens nuevos","memoria"
        task=next((e["message"] for e in rows if e["state"]=="running" and e["phase"]==1),"")
        focus=FOCUS[name] if not task.startswith("Casos ") else task+" · "+FOCUS[name]
        body+=f"""<article><div class="state {'active' if active else ''}">{label}</div><h2>{name.capitalize()}</h2>
        <p>{h(focus)}</p><small>{count} · {progress}</small></article>"""
    body+='</div>'
    if calls:
        body+=f'<div class="cost">{num(sum(r["input"] for r in calls))} de entrada · {num(sum(r["output"] for r in calls))} de salida · {num(sum(r["cached"] or 0 for r in calls))} en caché, ya incluidos en la entrada. El consumo se registra al finalizar cada llamada.</div>'
    body+='<div class="columns"><section><h2>'+("Conversación anterior" if mode=="reuse" else "Conversación")+'</h2><div class="filters">'
    for r in ("",*ROLES):
        body+=f'<a class="{"on" if r==role else ""}" href="/equipo?run={h(selected)}&amp;role={r}">{r.capitalize() or "Todos"}</a>'
    body+='</div>'
    for e in events:
        if e["state"] not in ("message","failed","history") or e["role"]=="equipo" or (role and role not in (e["role"],e["target"])):
            continue
        kind="Observación" if e["target"]=="equipo" else "Pregunta" if e["phase"]==1 else "Respuesta"
        if e["state"]=="history":
            kind="Recuperado de memoria"
        body+=f'<article class="bubble"><small>{clock(e["ts"])} · {kind}</small><br><b>{h(e["role"].capitalize())} → {h(e["target"].capitalize())}</b><p>{h(e["message"])}</p></article>'
    if not msg and mode!="reuse" and not any(e["state"]=="history" for e in events):
        body+='<p>Los mensajes aparecerán aquí al terminar las consultas.</p>'
    body+='</section><section><h2>Tu bandeja actual</h2>'
    for token,(plan,items) in ready.items():
        body+=f'<a class="item" href="/#p{token}"><small>Casos {h(", ".join(r["id"] for r in items))}</small><br>{h(plan["pattern"])} ↗</a>'
    if not ready:
        body+='<p>No hay planes para decidir.</p>'
    if waiting:
        body+=f'<p>{len(waiting)} casos en preparación</p>'
    body+='<h2>Rondas</h2><a href="/equipo">Seguir la última ronda</a>'
    for r in runs:
        body+=f'<a class="item" href="/equipo?run={h(r["run"])}">{datetime.fromtimestamp(r["ts"]).strftime("%d/%m · %H:%M:%S")} · {h(r["run"][:6])}</a>'
    sent=db.execute("SELECT event,sent FROM outbox WHERE ref=?",("team-"+source,)).fetchone()
    if sent:
        body+=f'<a class="item" target="_blank" rel="noopener" href="{h(site)}/issues/?query={sent["event"]}">Informe de Sentry ↗</a>' if site and sent["sent"] else '<p>Informe pendiente de envío</p>'
    return body+'</section></div>'

def screen(db,selected,role,site,nonce):
    img=ROOT.parent.parent/"Serdharma.jpg"
    logo=base64.b64encode(img.read_bytes()).decode() if img.exists() else ""
    css=(ROOT/"brand.css").read_text(encoding="utf8")+(ROOT/"monitor.css").read_text(encoding="utf8")
    main=fragment(db,selected,role,site)
    return (f"""<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Serdharma · Equipo</title><style>{css}</style><div class="brand"><img alt="" src="data:image/jpeg;base64,{logo}">
<strong>Serdharma</strong><a href="/radar">Radar</a><a href="/equipo" class="current">Equipo</a><a href="/">Decisiones <em id="badge">{len(queue(db)[0])}</em></a></div>
<div id="sync" role="status">Conectando…</div><main>{main}</main><script nonce="{nonce}">"""+"""
const main=document.querySelector('main'),sync=document.querySelector('#sync');
let previous='';
async function poll(){
 try{
  const result=await fetch('/actividad'+location.search,{cache:'no-store',signal:AbortSignal.timeout(6000)});
  if(!result.ok)throw Error();
  const data=await result.json();
  if(previous!==data.body){main.innerHTML=data.body;previous=data.body}
  document.querySelector('#badge').textContent=data.count;
  sync.textContent='● Conectado · '+new Date().toLocaleTimeString('es-ES');
 }catch{sync.textContent='Sin conexión · mostrando la última lectura'}
 setTimeout(poll,2500)
}
poll()</script></html>""").encode()
