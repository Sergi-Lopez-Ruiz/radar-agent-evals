from html import escape as h
from plans import queue,interval
from inbox import ROOT,ROLES

def render(db,nonce,site=""):
    ready,waiting,rows=queue(db)
    pending=sum(r['status']=='pending' for r in rows)
    import base64
    path=ROOT.parent.parent/"Serdharma.jpg"
    logo="data:image/jpeg;base64,"+base64.b64encode(path.read_bytes()).decode() if path.exists() else ""
    css=(ROOT/"brand.css").read_text(encoding="utf8")
    page=f"""<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Serdharma · Decisiones</title>
<style>{css}</style><div class="brand"><img alt="" src="{logo}"><strong>Serdharma</strong><a href="/radar" >Radar</a><a href="/equipo">Equipo</a><a href="/" class="current">Decisiones <em id="badge">{len(ready)}</em></a></div>
<div class="hero"><small>HINDSIGHT &nbsp; / &nbsp; REVISIÓN HUMANA</small><h1>Decisiones pendientes</h1>
<p>{len(ready)} planes para revisar &nbsp; · &nbsp; {pending} casos pendientes &nbsp; · &nbsp; {sum(r['status']=='agreed' for r in rows)} con consenso</p></div>
<nav class="deck">"""
    for token,(p,items) in ready.items():
        page+=f'<a href="#p{token}"><small>CASO{"S" if len(items)>1 else ""} {" · ".join(h(r["id"]) for r in items)}</small><br><b>{h(p["pattern"])}</b></a>'
    page+='</nav>'
    for r in waiting:
        page+=f'<p>Caso {h(r["id"])} · Los agentes deben completar el plan. No requiere respuesta todavía.</p>'
    page+='<aside class="audit"><b>Auditoría en Sentry</b>'
    for e in db.execute("SELECT event,kind,sent,created FROM outbox ORDER BY rowid DESC"):
        name={"report":"Informe","decision":"Decisión","team":"Ronda del equipo"}[e["kind"]]
        status="Envío aceptado" if e["sent"] else "Guardado local · pendiente de envío"
        link=f'<a target="_blank" rel="noopener" href="{h(site)}/issues/?query={e["event"]}">{name} ↗</a>' if site and e["sent"] else name
        page+=f'<br>{link} · {status} · {e["created"]} UTC · {e["event"][:8]}'
    page+='</aside><details><summary>Cómo leer las propuestas</summary>A · Total fijo &nbsp; B · Tarifa horaria &nbsp; C · Solo premio &nbsp; D · Pago incierto. Tú conservas la autoridad y la responsabilidad. Las decisiones solo afectan a los casos indicados.</details>'
    def trail(r):
        return "".join(f'<p><b>{h(e["role"].capitalize())} · {h(e["vote"])} · R{e["turn"]}</b><br>{h(e["note"])}</p>' for e in r["events"])
    for token,(p,items) in ready.items():
        keys=" y ".join(h(r["id"]) for r in items)
        page+=f'<article id="p{token}"><small>CASO{"S" if len(items)>1 else ""} {keys}</small><h2>{h(p["pattern"])}</h2><p>{h(p["finding"])}</p>'
        page+='<details><summary>Ofertas originales y trazas de los agentes</summary>'+''.join(f'<b>{h(r["id"])}</b> · {h(r["listing"])}'+trail(r) for r in items)+'</details>'
        page+=f'<form method="post" action="/answer"><input type="hidden" name="nonce" value="{nonce}"><input type="hidden" name="plan" value="{token}"><section>'
        for i,o in enumerate(p["options"]):
            page+=f'<label><header><input type="radio" name="choice" value="{i}" required> OPCIÓN {i+1} {"<span>Recomendada</span>" if i==p["recommended"] else ""}</header><b> {h(o["title"])}</b><p>{h(o["action"])}</p><p><b>Riesgo</b> · {h(o["risk"])}</p><small>{h(interval(o))}</small></label>'
        page+=f'</section><p><b>Recomendación · Opción {p["recommended"]+1}</b> &nbsp;{h(p["why"])}</p><details><summary>Qué sabemos sobre la confianza</summary>{h(p["limit"])}</details><p>Al confirmar se registran la elección y el plan en este equipo y se ponen en cola para Sentry.</p><button>Guardar decisión · {keys}</button></form></article>'
    for state,title in [('answered','Decisiones guardadas'),('agreed','Consenso provisional')]:
        group=[r for r in rows if r["status"]==state]
        if group:
            page+=f'<h2>{title} · {len(group)}</h2>'
            for r in group:
                page+=f'<details><summary>{h(r["id"])} · {h(r["answer"] or r["reason"])}</summary>{h(r["listing"])}{trail(r)}</details>'
    page+='<details><summary>Conversación entre agentes</summary>'
    for i,role in enumerate(ROLES):
        page+=f'<p><b>{role.capitalize()} → {ROLES[(i+1)%3]}</b><br>{h((ROOT/(role+"-note.txt")).read_text(encoding="utf8"))}</p>'
    return (page+"</details></html>").encode()
