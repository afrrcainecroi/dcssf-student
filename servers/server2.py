#!/usr/bin/env python3
"""Deterministic APP fixture for the DCSSF runtime lab."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs
from pathlib import Path
LOG = Path(__file__).resolve().parents[1] / "logs" / "app.log"
SESSIONS={"S-ALICE-001":"alice","S-BOB-001":"bob"}
class Handler(BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"
    def log_message(self,*_): pass
    def emit(self,s):
        with LOG.open("a",encoding="utf-8") as f:f.write(s+"\n")
    def send(self,status,body,headers=()):
        data=body.encode(); self.send_response(status)
        for k,v in headers:self.send_header(k,v)
        self.send_header("Content-Length",str(len(data))); self.send_header("Connection","close"); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        cookie=self.headers.get("Cookie",""); sid=""
        for part in cookie.split(";"):
            if part.strip().startswith("SESSION="):sid=part.strip().split("=",1)[1]
        user=SESSIONS.get(sid); path=self.path.split("?",1)[0]
        self.emit(f"APP|REQ|{user or 'anonymous'}|GET|{path}|{sid or '-'}")
        if not user:self.emit("APP|RESP|anonymous|401|NOT_AUTHORIZED");return self.send(401,"NOT_AUTHORIZED")
        body={"/account":f"ACCOUNT_{user.upper()}","/data":f"DATA_{user.upper()}","/profile":f"PROFILE_{user.upper()}","/admin":"ADMIN_DENIED" if user!="alice" else "ADMIN_ALICE"}.get(path, f"RESOURCE_{path.rsplit('/',1)[-1]}" if path.startswith("/resource/") else "APP_NOT_FOUND")
        self.emit(f"APP|RESP|{user}|200|{body}"); self.send(200,body,(("X-App-User",user),))
    def do_POST(self):
        raw=self.rfile.read(int(self.headers.get("Content-Length","0"))).decode("utf-8","replace"); form=parse_qs(raw)
        sid=""
        for part in self.headers.get("Cookie","").split(";"):
            if part.strip().startswith("SESSION="):sid=part.strip().split("=",1)[1]
        user=SESSIONS.get(sid); path=self.path.split("?",1)[0]
        self.emit(f"APP|REQ|{user or 'anonymous'}|POST|{path}|{sid or '-'}")
        if not user:self.emit("APP|RESP|anonymous|401|NOT_AUTHORIZED");return self.send(401,"NOT_AUTHORIZED")
        if path=="/transfer":
            trid=f"TR-{user.upper()}-001"; self.emit(f"APP|RESP|{user}|200|{trid}"); self.send(200,"TRANSFER_OK",(("X-Transfer-ID",trid),))
        else:self.emit(f"APP|RESP|{user}|404|NOT_FOUND");self.send(404,"NOT_FOUND")
HTTPServer(("127.0.0.1",5001),Handler).serve_forever()
