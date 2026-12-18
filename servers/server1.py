#!/usr/bin/env python3
"""Deterministic AUTH fixture for the DCSSF runtime lab."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs
from pathlib import Path

LOG = Path(__file__).resolve().parents[1] / "logs" / "auth.log"

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *_):
        pass
    def emit(self, text):
        with LOG.open("a", encoding="utf-8") as f: f.write(text + "\n")
    def user(self):
        return (self.headers.get("X-User") or "anonymous").strip()
    def txid(self, user):
        return self.headers.get("X-Transaction-ID") or ("TX-%s-001" % user.upper())
    def send(self, status, body, headers=()):
        data = body.encode()
        self.send_response(status)
        for k,v in headers: self.send_header(k,v)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        user=self.user(); tx=self.txid(user)
        self.emit(f"AUTH|REQ|{user}|GET|{self.path}|{tx}")
        body = {"/":"AUTH_ROOT", "/echo":"ECHO", "/observe":"OBSERVE", "/challenge":"CHALLENGE"}.get(self.path.split("?",1)[0], "AUTH_NOT_FOUND")
        self.emit(f"AUTH|RESP|{user}|200|{body}")
        self.send(200, body, (("X-Transaction-ID",tx),("X-User",user)))
    def do_POST(self):
        length=int(self.headers.get("Content-Length","0")); raw=self.rfile.read(length).decode("utf-8","replace")
        form=parse_qs(raw, keep_blank_values=True); user=(form.get("user") or [self.user()])[0]
        tx=self.txid(user); path=self.path.split("?",1)[0]
        self.emit(f"AUTH|REQ|{user}|POST|{path}|{tx}")
        if path == "/login":
            if (form.get("password") or [""])[0] == "good" and user in ("alice","bob"):
                sid="S-%s-001" % user.upper(); body="LOGIN_OK"
                self.emit(f"AUTH|RESP|{user}|200|SESSION={sid}")
                self.send(200,body,(("Set-Cookie",f"SESSION={sid}; Path=/"),("X-Transaction-ID",tx),("X-User",user)))
            else:
                body="LOGIN_FAILED"; failtx=f"TX-{user.upper()}-FAIL-001"
                self.emit(f"AUTH|RESP|{user}|401|LOGIN_FAILED")
                self.send(401,body,(("X-Transaction-ID",failtx),))
        elif path == "/logout":
            self.emit(f"AUTH|RESP|{user}|200|LOGOUT_OK"); self.send(200,"LOGOUT_OK",(("X-Transaction-ID",tx),))
        else:
            self.emit(f"AUTH|RESP|{user}|404|NOT_FOUND"); self.send(404,"NOT_FOUND")

HTTPServer(("127.0.0.1",5000),Handler).serve_forever()
