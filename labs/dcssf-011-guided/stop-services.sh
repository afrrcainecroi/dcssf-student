#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PIDFILE="$ROOT/run/services.pids"
if [[ ! -f "$PIDFILE" ]]; then echo "No recorded services."; exit 0; fi
while read -r pid; do kill "$pid" 2>/dev/null || true; done < "$PIDFILE"
rm -f "$PIDFILE"
echo "Lab backend services stopped."
