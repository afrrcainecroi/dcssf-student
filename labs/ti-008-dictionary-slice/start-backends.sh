#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN_DIR="$ROOT/run/backends"
mkdir -p "$RUN_DIR"
PID_FILE="$RUN_DIR/backend.pid"
if [[ -f "$PID_FILE" ]]; then
  old_pid="$(cat "$PID_FILE")"
  if kill -0 "$old_pid" 2>/dev/null; then
    echo "Refusing to start: recorded backend PID $old_pid is still alive." >&2
    exit 1
  fi
  rm -f "$PID_FILE"
fi
nohup python3 "$ROOT/backend.py" >"$RUN_DIR/backend.log" 2>&1 </dev/null &
backend_pid=$!
printf '%s\n' "$backend_pid" >"$PID_FILE"
sleep 0.2
if ! kill -0 "$backend_pid" 2>/dev/null; then
  cat "$RUN_DIR/backend.log" >&2
  rm -f "$PID_FILE"
  exit 1
fi
echo "Started TI-008 synthetic backends PID=$backend_pid"
