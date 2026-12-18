#!/usr/bin/env python3
"""Loopback-only synthetic backend for the ARS examples suite."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import argparse
import json
import os
import socket
import threading
from urllib.parse import urlsplit

LOCK = threading.Lock()
COUNTS = {}
REQUESTS = []
TOKEN = os.environ.get("DCSSF_LAB_ADMIN_TOKEN", "ars-examples-local-admin")

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def reply(self, status, body, content_type="application/json"):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self): self.handle_request()
    def do_POST(self): self.handle_request()
    def do_PUT(self): self.handle_request()
    def do_DELETE(self): self.handle_request()
    def do_PATCH(self): self.handle_request()

    def handle_request(self):
        parsed = urlsplit(self.path)
        if parsed.path == "/__lab/state":
            if self.headers.get("X-Lab-Admin") != TOKEN:
                self.reply(403, '{"error":"admin token required"}')
                return
            with LOCK:
                state = {"total": len(REQUESTS), "paths": dict(COUNTS), "requests": list(REQUESTS)}
            self.reply(200, json.dumps(state, sort_keys=True))
            return
        if parsed.path == "/__lab/reset":
            if self.headers.get("X-Lab-Admin") != TOKEN:
                self.reply(403, '{"error":"admin token required"}')
                return
            with LOCK:
                COUNTS.clear(); REQUESTS.clear()
            self.reply(200, '{"reset":true}')
            return
        length = min(int(self.headers.get("Content-Length", "0") or 0), 65536)
        body = self.rfile.read(length) if length else b""
        with LOCK:
            COUNTS[parsed.path] = COUNTS.get(parsed.path, 0) + 1
            REQUESTS.append({"path": parsed.path, "method": self.command,
                             "query": parsed.query, "body_bytes": len(body)})
            number = len(REQUESTS)
        self.reply(200, json.dumps({"backend":"ars-examples", "path":parsed.path,
                                   "method":self.command, "count":number}, sort_keys=True))

    def log_message(self, fmt, *args):
        print("backend", self.client_address[0], fmt % args, flush=True)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--listen-fd",type=int,required=True); a=ap.parse_args()
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler,bind_and_activate=False)
    server.socket.close()
    server.socket=socket.fromfd(a.listen_fd,socket.AF_INET,socket.SOCK_STREAM)
    os.close(a.listen_fd)
    server.server_address=server.socket.getsockname()
    server.server_name=server.server_address[0]
    server.server_port=server.server_address[1]
    server.daemon_threads=True
    print(f"listening loopback {server.server_address[0]}:{server.server_port}",flush=True)
    server.serve_forever(poll_interval=.2)

if __name__ == "__main__": main()
