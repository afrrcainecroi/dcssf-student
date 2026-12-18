#!/usr/bin/env bash
set -euo pipefail
LAB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$LAB_DIR/run/backend.pid"
if [[ ! -f "$PID_FILE" ]]; then echo "BACKEND_NOT_RUNNING"; exit 0; fi
PID="$(cat "$PID_FILE")"
if ! [[ "$PID" =~ ^[0-9]+$ ]]; then echo "PID file non valido: non arresto processi." >&2; exit 2; fi
if ! kill -0 "$PID" 2>/dev/null; then rm -f "$PID_FILE"; echo "BACKEND_NOT_RUNNING"; exit 0; fi
CMDLINE="$(tr '\0' ' ' <"/proc/$PID/cmdline")"
if [[ "$CMDLINE" != *"$LAB_DIR/server.py"* ]]; then
  echo "PID $PID non corrisponde al server di questo laboratorio; non arrestato." >&2
  exit 2
fi
kill -TERM "$PID"
for _ in {1..30}; do
  if ! kill -0 "$PID" 2>/dev/null; then rm -f "$PID_FILE"; echo "BACKEND_STOPPED"; exit 0; fi
  sleep .1
done
echo "Backend ancora attivo; verificare manualmente PID $PID." >&2
exit 1
