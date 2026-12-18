#!/usr/bin/env python3
"""Synthetic A/B HTTP backends. Labels are not inventory evidence."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import argparse
import threading


def make_handler(label, version):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = (f"LAB_BACKEND={label}\nCOMPONENT=Apache Log4j\nVERSION={version}\n")
            data = body.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, _format, *_args):
            return

    return Handler


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--a-port", type=int, default=33291)
    parser.add_argument("--b-port", type=int, default=33292)
    args = parser.parse_args()
    servers = [
        ThreadingHTTPServer(("127.0.0.1", args.a_port), make_handler("A", "2.14.1")),
        ThreadingHTTPServer(("127.0.0.1", args.b_port), make_handler("B", "2.17.1")),
    ]
    threads = [threading.Thread(target=s.serve_forever, daemon=True) for s in servers]
    for thread in threads:
        thread.start()
    print(f"TI-008 synthetic backends A={args.a_port} B={args.b_port}", flush=True)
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
