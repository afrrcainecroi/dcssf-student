#!/usr/bin/env bash
set -euo pipefail
LAB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DIST_ROOT="$(cd "$LAB_DIR/../.." && pwd)"
source "$DIST_ROOT/scripts/python-env.sh"
PID_FILE="$LAB_DIR/run/backend.pid"
mkdir -p "$LAB_DIR/run/reports"
if [[ -f "$PID_FILE" ]] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
  echo "Backend già in esecuzione (PID $(cat "$PID_FILE"))." >&2
  exit 1
fi
if ! "$PYTHON" - <<'PY'
import socket
s=socket.socket()
try:
    s.bind(("127.0.0.1",32880))
finally:
    s.close()
PY
then
  echo "Porta backend 127.0.0.1:32880 già occupata; non avvio né arresto processi estranei." >&2
  exit 1
fi
"$PYTHON" "$LAB_DIR/server.py" >>"$LAB_DIR/run/backend.log" 2>&1 &
echo "$!" > "$PID_FILE"
for _ in {1..30}; do
  if "$PYTHON" -c 'import socket; s=socket.create_connection(("127.0.0.1",32880),.2); s.close()' 2>/dev/null; then
    echo "BACKEND_READY 127.0.0.1:32880"
    exit 0
  fi
  sleep .1
done
echo "Backend non pronto; leggere labs/sqli-hyperscan/run/backend.log" >&2
exit 1
