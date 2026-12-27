"""Private, read-only snapshots and non-destructive recovery checks."""
import hashlib, json, sqlite3, tempfile, zipfile, time, os
from html import escape as h
from pathlib import Path
from datetime import datetime,timezone
from inbox import ROOT, snapshot
from plans import queue

def digest(data):
    return hashlib.sha256(data).hexdigest()

def offline(db):
    ready,waiting,rows=queue(db)
    css=(ROOT/"brand.css").read_text(encoding="utf8")
    page=f"""<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';img-src data:">
<title>Serdharma · Archivo de decisiones</title><style>{css}article p{{white-space:pre-wrap}}</style>
<div class="brand">"""
    logo=ROOT.parent.parent/"Serdharma.jpg"
    if logo.exists():
        import base64
        page+='<img alt="" src="data:image/jpeg;base64,'+base64.b64encode(logo.read_bytes()).decode()+'">'
    page+=f"""<strong>Serdharma</strong> Solo lectura</div><div class="hero"><small>HINDSIGHT · ARCHIVO LOCAL</small>
<h1>Historial de decisiones</h1><p>{len(rows)} ofertas · {len(ready)} planes pendientes · {sum(r["status"]=="answered" for r in rows)} casos respondidos</p></div>"""
    page+='<h2>Registro de envíos</h2>'
    for r in db.execute("SELECT event,kind,created,sent FROM outbox ORDER BY rowid DESC"):
        page+=f'<p class="audit">{"Informe" if r["kind"]=="report" else "Decisión"} · {h(r["created"])} UTC · {"Envío aceptado" if r["sent"] else "Pendiente"}<br>{h(r["event"])}</p>'
    plans={k:(p,None) for k,(p,items) in ready.items()}
    for row in db.execute("SELECT token,plan,choice FROM selected_plans"):
        plans[row["token"]]=(json.loads(row["plan"]),row["choice"])
    for p,choice in plans.values():
        state="Pendiente" if choice is None else "Elegida · "+p["options"][choice]["title"]
        page+=f'<article><small>{h(state)}</small><h2>{h(p["pattern"])}</h2><p>{h(p["finding"])}</p>'
        for i,o in enumerate(p["options"]):
            page+=f'<p><b>{i+1}. {h(o["title"])}</b> · {h(o["action"])}<br>Riesgo · {h(o["risk"])}</p>'
        page+=f'<p><b>Recomendación · {p["recommended"]+1}</b> {h(p["why"])}</p><p>{h(p["limit"])}</p></article>'
    page+='<h2>Evaluaciones por oferta</h2>'
    for r in rows:
        page+=f'<details><summary>{h(r["id"])} · {h(r["listing"])}</summary><p>{h(r["answer"] or r["reason"])}</p>'
        for e in r["events"]:
            page+=f'<p><b>{h(e["role"])} · R{e["turn"]} · {h(e["vote"])}</b> {h(e["note"])}</p>'
        page+='</details>'
    return (page+"</html>").encode()

def verify(path,target):
    # Never overwrite an operational database or execute code from the archive.
    with zipfile.ZipFile(path) as z:
        manifest=json.loads(z.read("manifest.json"))
        for name,value in manifest.items():
            if digest(z.read(name))!=value:
                raise ValueError("Checksum mismatch")
        if "decisions.sqlite" not in manifest:
            raise ValueError("Missing database")
        with target.open("xb") as f:
            f.write(z.read("decisions.sqlite"))
    db=sqlite3.connect(target.as_uri()+"?mode=ro",uri=True)
    try:
        if db.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
            raise ValueError("Invalid database")
        return [db.execute("SELECT count(*) FROM "+t).fetchone()[0] for t in ("cases","events","decisions","outbox")]
    finally:
        db.close()

def backup(source,folder):
    folder=folder.resolve()
    folder.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        tmp=Path(temp)
        db=sqlite3.connect(tmp/"decisions.sqlite")
        try:
            source.backup(db)
            db.row_factory=sqlite3.Row
            files={"Informe.html":offline(db)}
            for row in db.execute("SELECT event,body FROM outbox"):
                files["events/"+row["event"]+".json"]=row["body"].encode()
            totals=[db.execute("SELECT count(*) FROM "+t).fetchone()[0] for t in ("cases","events","decisions","outbox")]
        finally:
            db.close()
        files["decisions.sqlite"]=(tmp/"decisions.sqlite").read_bytes()
        for p in ROOT.glob("*.plan.json"):
            files["plans/"+p.name]=p.read_bytes()
        files["manifest.json"]=json.dumps({k:digest(v) for k,v in files.items()},indent=2).encode()
        with zipfile.ZipFile(tmp/"backup.zip","x",zipfile.ZIP_DEFLATED) as z:
            for k,v in files.items():
                z.writestr(k,v)
        if verify(tmp/"backup.zip",tmp/"recovered.sqlite")!=totals:
            raise ValueError("Recovery mismatch")
        dest=folder/("Serdharma-"+datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")+".zip")
        os.replace(tmp/"backup.zip",dest)
        for name,content in (("Informe.html",files["Informe.html"]),("latest.txt",dest.name.encode())):
            (tmp/name).write_bytes(content)
            os.replace(tmp/name,folder/name)
        return dest,totals

def watch(database,folder):
    db=sqlite3.connect(Path(database).resolve().as_uri()+"?mode=ro",uri=True)
    previous=None
    while True:
        try:
            version=db.execute("PRAGMA data_version").fetchone()[0]
            if version!=previous:
                backup(db,Path(folder))
                previous=version
        except Exception as exc:
            print("Backup pending",type(exc).__name__,flush=True)
        time.sleep(5)

if __name__=="__main__":
    import sys
    if "--watch" in sys.argv:
        import msvcrt
        folder=Path(sys.argv[2])
        folder.mkdir(exist_ok=True,parents=True)
        with (folder/"watch.lock").open("a+b") as lock:
            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
            except OSError:
                sys.exit(0)
            watch(sys.argv[1],folder)
        sys.exit(0)
    db=sqlite3.connect(Path(sys.argv[1]).resolve().as_uri()+"?mode=ro",uri=True)
    print(backup(db,Path(sys.argv[2])))
