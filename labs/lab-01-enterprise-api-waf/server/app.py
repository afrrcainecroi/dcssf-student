#!/usr/bin/env python3
"""Loopback-only synthetic API; SQL effects are simulated, never executed."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
import json, os, threading

PORT = 32801
TOKEN = os.environ.get("DCSSF_LAB_ADMIN_TOKEN", "local-lab-only")
LOCK = threading.Lock()
EVENTS = []

class Handler(BaseHTTPRequestHandler):
    def reply(self, status, value):
        data=json.dumps(value,sort_keys=True).encode()
        self.send_response(status); self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(data))); self.send_header("Cache-Control","no-store")
        self.end_headers(); self.wfile.write(data)
    def dispatch(self):
        parsed=urlsplit(self.path); qs=parse_qs(parsed.query,keep_blank_values=True)
        if parsed.path in ("/__lab/state","/__lab/reset"):
            if self.client_address[0] != "127.0.0.1" or self.headers.get("X-Lab-Admin") != TOKEN:
                return self.reply(404,{"error":"not found"})
            with LOCK:
                if parsed.path.endswith("reset"):
                    EVENTS.clear(); return self.reply(200,{"ok":True})
                return self.reply(200,{"count":len(EVENTS),"events":list(EVENTS)})
        if parsed.path != "/api/search": return self.reply(404,{"error":"not found"})
        q=qs.get("q",[""])[0]; tenant=qs.get("tenant",[""])[0]
        # A harmless in-memory mock: marker simulates an unsafe SQL result set.
        injected=q == "' OR '1'='1"
        rows=[{"id":"SYN-001","tenant":"acme","name":"Synthetic record"}]
        if injected: rows += [{"id":"SYN-002","tenant":"other","name":"Synthetic exposed row"}]
        item={"method":self.command,"path":parsed.path,"q":q,"tenant":tenant,"simulated_injection":injected}
        with LOCK: EVENTS.append(item)
        self.reply(200,{"ok":True,"tenant":tenant,"records":rows,"simulated_injection":injected})
    do_GET=dispatch
    do_POST=dispatch
    do_PUT=dispatch
    do_DELETE=dispatch
    def log_message(self,*_): pass

if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1",PORT),Handler).serve_forever()
