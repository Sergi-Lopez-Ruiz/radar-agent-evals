"""Private local review desk. Human answers never update rules."""
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import parse_qs
from html import escape as h
import secrets, argparse
from inbox import connect,import_round,ROOT
from plans import choose,queue
from cards import render
from journal import report, worker
from team import setup
from monitor import screen,fragment
from pathlib import Path
import threading,json

def serve(db,port,wake,site,radar):
    setup(db)
    nonce=secrets.token_urlsafe(32)
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get("Host")!=host:
                return self.send_error(404)
            if self.path=="/counts":
                data=json.dumps({"plans":len(queue(db)[0])}).encode()
                self.send_response(200)
                if self.headers.get("Origin")=="null":
                    self.send_header("Access-Control-Allow-Origin","null")
                self.send_header("Cache-Control","no-store")
                self.send_header("Content-Type","application/json")
                self.end_headers()
                self.wfile.write(data)
                return
            path,_,query=self.path.partition("?")
            if path in ("/equipo","/actividad"):
                params=parse_qs(query)
                selected=params.get("run",[""])[0]
                role=params.get("role",[""])[0]
                if path=="/actividad":
                    data=json.dumps(dict(count=len(queue(db)[0]),body=fragment(db,selected,role,site))).encode()
                    self.send_response(200)
                    self.send_header("Content-Type","application/json")
                    self.send_header("Cache-Control","no-store")
                    self.end_headers()
                    self.wfile.write(data)
                    return
                script=secrets.token_urlsafe(24)
                data=screen(db,selected,role,site,script)
            elif self.path=="/radar" and radar:
                data=Path(radar).read_bytes()
            elif self.path=="/":
                data=render(db,nonce,site)
            else:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type","text/html;charset=utf-8")
            self.send_header("Cache-Control","no-store")
            if path=="/equipo":
                self.send_header("Content-Security-Policy",f"default-src 'none'; script-src 'nonce-{script}'; connect-src 'self'; style-src 'unsafe-inline'; img-src data:; frame-ancestors 'none'; base-uri 'none'")
            if self.path=="/": self.send_header("Content-Security-Policy","img-src data:; default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'")
            self.send_header("Content-Length",str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        def do_POST(self):
            if self.path!="/answer" or self.headers.get("Host")!=host or self.headers.get("Origin")!="http://"+host:
                return self.send_error(403)
            try:
                n=int(self.headers["Content-Length"])
                if not 0<n<=26000:
                    raise ValueError()
                form=parse_qs(self.rfile.read(n).decode())
                if form["nonce"]!=[nonce]:
                    return self.send_error(403)
                if len(form["choice"])!=1 or len(form["plan"])!=1:
                    raise ValueError()
                choose(db,form["plan"][0],form["choice"][0])
                wake.set()
            except (KeyError,ValueError,TypeError):
                return self.send_error(400)
            self.send_response(303)
            self.send_header("Location","/")
            self.end_headers()
    server=HTTPServer(("127.0.0.1",port),Handler)
    host="127.0.0.1:"+str(server.server_port)
    print("http://"+host+"/",flush=True)
    server.serve_forever()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("database")
    p.add_argument("--port",type=int,default=0)
    p.add_argument("--dsn")
    p.add_argument("--site",default="")
    p.add_argument("--radar")
    args=p.parse_args()
    db=connect(args.database)
    import_round(db,1)
    report(db)
    wake=threading.Event()
    if args.dsn:
        threading.Thread(target=worker,args=(args.database,args.dsn,wake),daemon=True).start()
    serve(db,args.port,wake,args.site,args.radar)
