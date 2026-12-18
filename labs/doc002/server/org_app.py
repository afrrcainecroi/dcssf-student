#!/usr/bin/env python3
"""Loopback-only, deliberately permissive test application for DCSSF labs."""
import argparse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import threading
from urllib.parse import urlsplit

class State:
    def __init__(self):
        self.lock = threading.Lock()
        self.requests = []
    def add(self, item):
        with self.lock:
            self.requests.append(item)
    def reset(self):
        with self.lock:
            self.requests.clear()
    def snapshot(self):
        with self.lock:
            return list(self.requests)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--role", required=True)
    parser.add_argument("--port", required=True, type=int)
    parser.add_argument("--log", required=True)
    args = parser.parse_args()
    state = State()
    admin_token = os.environ.get("DCSSF_LAB_ADMIN_TOKEN", "local-lab-only")
    log_path = Path(args.log)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        def send_json(self, status, value):
            payload = json.dumps(value, ensure_ascii=False, sort_keys=True).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(payload)
        def record(self):
            length = min(int(self.headers.get("Content-Length", "0") or 0), 1_000_000)
            if length:
                self.rfile.read(length)
            parsed = urlsplit(self.path)
            item = {
                "at": datetime.now(timezone.utc).isoformat(),
                "role": args.role,
                "method": self.command,
                "path": parsed.path,
                "correlation_id": self.headers.get("X-Correlation-ID", ""),
            }
            state.add(item)
            with log_path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(item, ensure_ascii=False) + "\n")
            return parsed.path, item
        def admin(self, path):
            if path not in ("/__lab/state", "/__lab/reset"):
                return False
            if self.client_address[0] not in ("127.0.0.1", "::1") or self.headers.get("X-Lab-Admin") != admin_token:
                self.send_json(404, {"error": "not found"})
                return True
            if path == "/__lab/reset" and self.command == "POST":
                state.reset()
                self.send_json(200, {"ok": True, "role": args.role})
            elif path == "/__lab/state" and self.command == "GET":
                items = state.snapshot()
                self.send_json(200, {"role": args.role, "count": len(items), "requests": items})
            else:
                self.send_json(405, {"error": "method not allowed"})
            return True
        def dispatch(self):
            path = urlsplit(self.path).path
            if self.admin(path):
                return
            path, item = self.record()
            # This server models a vulnerable application: it accepts routed
            # requests and records them. Access controls belong in DCSSF rules.
            self.send_json(200, {
                "accepted": True, "service": args.role, "path": path,
                "method": self.command, "correlation_id": item["correlation_id"],
            })
        do_GET = dispatch
        do_POST = dispatch
        do_PUT = dispatch
        do_PATCH = dispatch
        do_DELETE = dispatch
        do_OPTIONS = dispatch
        def log_message(self, _format, *_args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"{args.role} listening on 127.0.0.1:{args.port}", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()

if __name__ == "__main__":
    main()
