#!/usr/bin/env bash
set -euo pipefail
_TEST_SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
_TEST_ROOT="$_TEST_SCRIPT_DIR"
while [[ ! -f "$_TEST_ROOT/scripts/python-env.sh" && "$_TEST_ROOT" != / ]]; do _TEST_ROOT="$(dirname "$_TEST_ROOT")"; done
source "$_TEST_ROOT/scripts/python-env.sh"
unset _TEST_SCRIPT_DIR _TEST_ROOT
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID="$ROOT/run/service.pid"
mkdir -p "$ROOT/run/reports"
if [[ -f "$PID" ]] && kill -0 "$(cat "$PID")" 2>/dev/null; then echo "API service already running" >&2; exit 1; fi
"$PYTHON" "$ROOT/server/app.py" >"$ROOT/run/service.log" 2>&1 &
echo "$!" > "$PID"
for _ in {1..30}; do
  if "$PYTHON" -c 'import socket; s=socket.create_connection(("127.0.0.1",32802),.2); s.close()' 2>/dev/null; then echo "Synthetic API listening on 127.0.0.1:32802"; exit 0; fi
  sleep .1
done
echo "API did not start; inspect $ROOT/run/service.log" >&2; exit 1
