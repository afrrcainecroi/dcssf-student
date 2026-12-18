#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$ROOT/run/backends/backend.pid"
if [[ ! -f "$PID_FILE" ]]; then
  echo "No recorded TI-008 backend process."
  exit 0
fi
backend_pid="$(cat "$PID_FILE")"
if ! kill -0 "$backend_pid" 2>/dev/null; then
  rm -f "$PID_FILE"
  echo "Removed stale TI-008 backend PID file."
  exit 0
fi
cmdline="$(tr '\0' ' ' <"/proc/$backend_pid/cmdline" 2>/dev/null || true)"
if [[ "$cmdline" != *"$ROOT/backend.py"* ]]; then
  echo "Refusing to stop PID $backend_pid: it is not this fixture backend." >&2
  exit 1
fi
kill "$backend_pid"
for _ in {1..30}; do
  if ! kill -0 "$backend_pid" 2>/dev/null; then break; fi
  sleep 0.1
done
if kill -0 "$backend_pid" 2>/dev/null; then
  echo "Backend PID $backend_pid did not stop; refusing escalation." >&2
  exit 1
fi
rm -f "$PID_FILE"
echo "Stopped TI-008 synthetic backends."
