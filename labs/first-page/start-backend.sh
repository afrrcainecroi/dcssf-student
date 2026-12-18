#!/usr/bin/env bash
set -euo pipefail
_TEST_SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
_TEST_ROOT="$_TEST_SCRIPT_DIR"
while [[ ! -f "$_TEST_ROOT/scripts/python-env.sh" && "$_TEST_ROOT" != / ]]; do _TEST_ROOT="$(dirname "$_TEST_ROOT")"; done
source "$_TEST_ROOT/scripts/python-env.sh"
unset _TEST_SCRIPT_DIR _TEST_ROOT
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
"$PYTHON" - <<'PY'
import socket
s=socket.socket()
try:
    s.bind(("127.0.0.1",35410))
except OSError as exc:
    raise SystemExit(f"127.0.0.1:35410 is already in use ({exc}); no process was stopped.")
finally:
    s.close()
PY
echo "PYTHON_EXECUTABLE=$PYTHON"
exec "$PYTHON" "$ROOT/server.py" --host 127.0.0.1 --port 35410
