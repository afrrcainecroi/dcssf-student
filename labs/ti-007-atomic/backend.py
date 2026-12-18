#!/usr/bin/env python3
"""Loopback-only endpoints for the atomic snapshot regression lab."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading
from urllib.parse import parse_qs, urlsplit


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--old-port", type=int, default=32991)
    parser.add_argument("--new-port", type=int, default=32992)
    parser.add_argument("--state-dir", type=Path, default=Path("run/backends"))
    args = parser.parse_args()
    args.state_dir.mkdir(parents=True, exist_ok=True)
    old_entered = args.state_dir / "old-snapshot-request-entered"
    release_old = threading.Event()
    token = "atomic-lab-local-only"

    def make_handler(role):
        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def send_text(self, status, value):
                payload = value.encode()
                self.send_response(status)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(payload)

            def do_POST(self):
                parsed = urlsplit(self.path)
                if parsed.path != "/__lab/release-old" or role != "OLD":
                    self.send_text(404, "NOT_FOUND")
                    return
                if self.client_address[0] not in ("127.0.0.1", "::1") or self.headers.get("X-Lab-Admin") != token:
                    self.send_text(404, "NOT_FOUND")
                    return
                release_old.set()
                self.send_text(200, "RELEASED")

            def do_GET(self):
                parsed = urlsplit(self.path)
                if parsed.path == "/atomic/snapshot" and role == "OLD":
                    old_entered.write_text("entered\n", encoding="utf-8")
                    if not release_old.wait(30):
                        self.send_text(504, "OLD_BACKEND_GATE_TIMEOUT")
                        return
                    self.send_text(200, "SNAPSHOT_OLD")
                    return
                if parsed.path == "/atomic/snapshot":
                    self.send_text(200, "SNAPSHOT_NEW")
                    return
                if parsed.path == "/atomic/route":
                    query = parse_qs(parsed.query)
                    tag = query.get("tag", [""])[0]
                    self.send_text(200, f"ROUTE_{role}:{tag}")
                    return
                self.send_text(200, f"BACKEND_{role}")

            def log_message(self, _format, *_args):
                return

        return Handler

    servers = [
        ThreadingHTTPServer(("127.0.0.1", args.old_port), make_handler("OLD")),
        ThreadingHTTPServer(("127.0.0.1", args.new_port), make_handler("NEW")),
    ]
    threads = [threading.Thread(target=server.serve_forever, daemon=True) for server in servers]
    for thread in threads:
        thread.start()
    print(f"atomic backends OLD={args.old_port} NEW={args.new_port}", flush=True)
    try:
        for thread in threads:
            thread.join()
    except KeyboardInterrupt:
        pass
    finally:
        for server in servers:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    main()
