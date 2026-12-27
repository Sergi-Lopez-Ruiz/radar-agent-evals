"""Persist the human queue independently of the research agents."""
import json, sqlite3
from pathlib import Path
ROOT=Path(__file__).resolve().parent
ROLES=("investigador","ingeniero","auditor")
def listings():
    return dict(line.split("|",1) for line in (ROOT/"listings.txt").read_text(encoding="utf8").splitlines())

def read_votes(path):
    rows=json.loads(path.read_text(encoding="utf-8-sig"))
    votes={k:[vote,reason] for k,vote,reason in rows}
    if len(rows)!=len(votes) or set(votes)!=set(listings()):
        raise ValueError("Invalid trace IDs")
    for vote,reason in votes.values():
        if vote not in ("A","B","C","D","?") or not isinstance(reason,str) or not reason.strip():
            raise ValueError("Invalid vote")
    return votes

def connect(path):
    db=sqlite3.connect(path)
    db.row_factory=sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY, listing TEXT, status TEXT, reason TEXT, answer TEXT, updated TEXT);
    CREATE TABLE IF NOT EXISTS events(id TEXT, turn INTEGER, role TEXT, vote TEXT, note TEXT,
        PRIMARY KEY(id,turn,role));
    CREATE TABLE IF NOT EXISTS decisions(id TEXT, answer TEXT, recorded TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS selected_plans(id TEXT PRIMARY KEY, token TEXT, choice INTEGER, plan TEXT);
    CREATE TABLE IF NOT EXISTS outbox(event TEXT PRIMARY KEY, kind TEXT, ref TEXT UNIQUE, body TEXT,
        created TEXT DEFAULT CURRENT_TIMESTAMP, sent TEXT, attempts INTEGER DEFAULT 0, last_status TEXT);
    """)
    return db

def submit(db,key,text,turn,role,vote,note):
    if role not in ROLES or turn not in (1,2,3) or vote not in ("A","B","C","D","?") or not note.strip():
        raise ValueError("Invalid observation")
    with db:
        db.execute("INSERT OR IGNORE INTO cases VALUES(?,?,'working','',NULL,CURRENT_TIMESTAMP)",(key,text))
        case=db.execute("SELECT * FROM cases WHERE id=?",(key,)).fetchone()
        if case["listing"]!=text:
            raise ValueError("Case ID reused")
        prior=db.execute("SELECT vote,note FROM events WHERE id=? AND turn=? AND role=?",(key,turn,role)).fetchone()
        if prior:
            if tuple(prior)!=(vote,note):
                raise ValueError("Immutable trace")
            return
        if case["status"]!="working":
            # Keep concurrent submissions as evidence without reopening the case.
            if case["status"]=="pending" and turn==db.execute("SELECT MAX(turn) FROM events WHERE id=?",(key,)).fetchone()[0]:
                db.execute("INSERT INTO events VALUES(?,?,?,?,?)",(key,turn,role,vote,note))
            return
        if turn>1 and db.execute("SELECT COUNT(*) FROM events WHERE id=? AND turn=?",(key,turn-1)).fetchone()[0]!=3:
            raise ValueError("Missing earlier round")
        db.execute("INSERT INTO events VALUES(?,?,?,?,?)",(key,turn,role,vote,note))
        votes=[r[0] for r in db.execute("SELECT vote FROM events WHERE id=? AND turn=?",(key,turn))]
        if vote=="?":
            state,reason="pending","Criterio de Sergio"
        elif len(votes)<3:
            return
        elif len(set(votes))==1:
            state,reason="agreed",vote
        elif turn==3:
            state,reason="pending","Tres rondas sin consenso"
        else:
            return
        db.execute("UPDATE cases SET status=?,reason=?,updated=CURRENT_TIMESTAMP WHERE id=?",(state,reason,key))

def answer(db,key,decision):
    if not isinstance(decision,str) or not 1<=len(decision.strip())<=2000:
        raise ValueError("Missing or oversized response")
    with db:
        change=db.execute("UPDATE cases SET status='answered',answer=?,updated=CURRENT_TIMESTAMP WHERE id=? AND status='pending'",(decision.strip(),key))
        if change.rowcount!=1:
            raise ValueError("Not pending")
        db.execute("INSERT INTO decisions(id,answer) VALUES(?,?)",(key,decision.strip()))

def import_round(db,turn):
    texts=listings()
    suffix="" if turn==1 else str(turn)
    traces={role:read_votes(ROOT/(role+suffix+".json")) for role in ROLES}
    for key,text in texts.items():
        # A first-pass question freezes only this case. Preserve all independent observations as evidence.
        for role in sorted(ROLES,key=lambda r:traces[r][key][0]=="?"):
            submit(db,key,text,turn,role,*traces[role][key])
    return traces

def snapshot(db):
    result=[]
    for row in db.execute("SELECT * FROM cases ORDER BY id"):
        events=[dict(e) for e in db.execute("SELECT * FROM events WHERE id=? ORDER BY turn,role",(row["id"],))]
        result.append(dict(row,events=events))
    return result
