#!/usr/bin/env bash
set -euo pipefail
_TEST_SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
_TEST_ROOT="$_TEST_SCRIPT_DIR"
while [[ ! -f "$_TEST_ROOT/scripts/python-env.sh" && "$_TEST_ROOT" != / ]]; do _TEST_ROOT="$(dirname "$_TEST_ROOT")"; done
source "$_TEST_ROOT/scripts/python-env.sh"
unset _TEST_SCRIPT_DIR _TEST_ROOT
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$ROOT/run/backends/backend.pid"
LOG_FILE="$ROOT/run/backends/backend.log"
mkdir -p "$ROOT/run/backends"
if [[ -f "$PID_FILE" ]]; then
  echo "Backend PID file exists; inspect it and run stop-backends.sh before restarting." >&2
  exit 1
fi
for port in 32991 32992; do
  "$PYTHON" - "$port" <<'PY' || { echo "Loopback port $port is occupied." >&2; exit 1; }
import socket, sys
s = socket.socket(); s.settimeout(.2)
try: sys.exit(1 if s.connect_ex(("127.0.0.1", int(sys.argv[1]))) == 0 else 0)
finally: s.close()
PY
done
rm -f "$ROOT/run/backends/old-snapshot-request-entered"
nohup "$PYTHON" "$ROOT/backend.py" --state-dir "$ROOT/run/backends" >>"$LOG_FILE" 2>&1 &
pid=$!
printf '%s\n' "$pid" > "$PID_FILE"
sleep 0.3
kill -0 "$pid" || { echo "Backend failed; inspect $LOG_FILE" >&2; rm -f "$PID_FILE"; exit 1; }
echo "Atomic lab backends started (PID $pid)."
