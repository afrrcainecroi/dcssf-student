#!/usr/bin/env python3
"""Backend HTTP sintetico, limitato a loopback, per il laboratorio introduttivo."""
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import argparse
import json
import threading
from urllib.parse import urlsplit

LOCK = threading.Lock()
COUNTS = Counter()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def reply(self, status, body, content_type="text/plain; charset=utf-8"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/__lab/state":
            with LOCK:
                state = dict(COUNTS)
            self.reply(200, json.dumps(state, sort_keys=True), "application/json")
            return
        with LOCK:
            COUNTS[path] += 1
            count = COUNTS[path]
        if path == "/riservata":
            self.reply(200, "Pagina riservata: il backend l'ha consegnata senza protezione.\n")
        elif path == "/pubblica":
            self.reply(200, "Pagina pubblica: richiesta ricevuta dal backend.\n")
        else:
            self.reply(404, "Pagina non trovata.\n")
        print(f"RICHIESTA {self.command} {path} count={count}", flush=True)

    def log_message(self, fmt, *args):
        return


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1", choices=("127.0.0.1",))
    parser.add_argument("--port", type=int, default=35410)
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"BACKEND_READY http://{args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("BACKEND_STOPPED", flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
