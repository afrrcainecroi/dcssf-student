#!/usr/bin/env bash
set -euo pipefail
_TEST_SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
_TEST_ROOT="$_TEST_SCRIPT_DIR"
while [[ ! -f "$_TEST_ROOT/scripts/python-env.sh" && "$_TEST_ROOT" != / ]]; do _TEST_ROOT="$(dirname "$_TEST_ROOT")"; done
source "$_TEST_ROOT/scripts/python-env.sh"
unset _TEST_SCRIPT_DIR _TEST_ROOT
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN="$ROOT/run"
mkdir -p "$RUN/reports"
if [[ -f "$RUN/services.pids" ]]; then echo "Services already recorded; run stop-services.sh" >&2; exit 1; fi
: > "$RUN/services.pids"
start_one() {
  local role="$1" port="$2" log="$RUN/$1.log"
  "$PYTHON" "$ROOT/../doc002/server/org_app.py" --role "$role" --port "$port" --log "$RUN/$role.jsonl" >"$log" 2>&1 &
  echo "$!" >> "$RUN/services.pids"
}
start_one service-a 32781
start_one service-b 32782
for port in 32781 32782; do
  for _ in {1..40}; do
    if "$PYTHON" -c "import socket;s=socket.create_connection(('127.0.0.1',$port),.2);s.close()" 2>/dev/null; then break; fi
    sleep .1
  done
  "$PYTHON" -c "import socket;s=socket.create_connection(('127.0.0.1',$port),.5);s.close()"
done
echo "Two backend services listening on loopback ports 32781 and 32782."
