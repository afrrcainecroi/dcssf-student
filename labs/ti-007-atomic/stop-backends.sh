#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$ROOT/run/backends/backend.pid"
if [[ ! -f "$PID_FILE" ]]; then echo "No atomic-lab backend PID file."; exit 0; fi
pid="$(cat "$PID_FILE")"
if [[ ! "$pid" =~ ^[0-9]+$ || ! -r "/proc/$pid/cmdline" ]]; then
  echo "Stale or invalid backend PID file; inspect before removal." >&2
  exit 1
fi
cmd="$(tr '\0' ' ' <"/proc/$pid/cmdline")"
if [[ "$cmd" != *"$ROOT/backend.py"* ]]; then
  echo "PID $pid is not this lab's backend; refusing to signal it." >&2
  exit 1
fi
kill "$pid"
for _ in {1..50}; do
  kill -0 "$pid" 2>/dev/null || break
  sleep 0.1
done
if kill -0 "$pid" 2>/dev/null; then
  echo "Backend PID $pid did not stop; refusing escalation." >&2
  exit 1
fi
rm -f "$PID_FILE"
echo "Atomic lab backends stopped."
