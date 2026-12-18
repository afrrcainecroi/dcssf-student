#!/usr/bin/env python3
"""Loopback-only HTTP sink. It records traffic and never executes SQL."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import os
import threading

HOST = "127.0.0.1"
PORT = 32880
TOKEN = os.environ.get("DCSSF_LAB_ADMIN_TOKEN", "local-lab-only")
ROOT = Path(__file__).resolve().parent
LOG = ROOT / "run" / "backend.jsonl"
LOCK = threading.Lock()
COUNT = 0


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, value):
        body = json.dumps(value, sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != "/__lab/state" or self.client_address[0] != "127.0.0.1":
            return self.reply(404, {"error": "not found"})
        if self.headers.get("X-Lab-Admin") != TOKEN:
            return self.reply(404, {"error": "not found"})
        with LOCK:
            return self.reply(200, {"search_requests": COUNT})

    def do_POST(self):
        global COUNT
        if self.path != "/search":
            return self.reply(404, {"error": "not found"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.reply(400, {"error": "invalid content length"})
        if length < 0 or length > 65536:
            return self.reply(413, {"error": "body too large"})
        body = self.rfile.read(length)
        with LOCK:
            COUNT += 1
            record = {"count": COUNT, "body_hex": body.hex()}
            LOG.parent.mkdir(parents=True, exist_ok=True)
            with LOG.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(record, sort_keys=True) + "\n")
            response = {"ok": True, "backend_count": COUNT, "received_bytes": len(body)}
        return self.reply(200, response)

    def log_message(self, *_args):
        return


if __name__ == "__main__":
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
