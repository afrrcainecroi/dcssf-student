#!/usr/bin/env bash
set -euo pipefail
_TEST_SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
_TEST_ROOT="$_TEST_SCRIPT_DIR"
while [[ ! -f "$_TEST_ROOT/scripts/python-env.sh" && "$_TEST_ROOT" != / ]]; do _TEST_ROOT="$(dirname "$_TEST_ROOT")"; done
source "$_TEST_ROOT/scripts/python-env.sh"
unset _TEST_SCRIPT_DIR _TEST_ROOT
"$PYTHON" - <<'PY'
import socket
ports=(35400,35401,35402,35405,35406,35407,35408,35410)
occupied=[]
for port in ports:
    sock=socket.socket()
    try: sock.bind(("127.0.0.1",port))
    except OSError: occupied.append(port)
    finally: sock.close()
if occupied:
    raise SystemExit("PORTE_OCCUPATE " + " ".join(map(str,occupied)))
print("PORTS_FREE " + " ".join(map(str,ports)))
PY
