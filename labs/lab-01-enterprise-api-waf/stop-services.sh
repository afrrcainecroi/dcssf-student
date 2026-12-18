#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID="$ROOT/run/service.pid"
[[ -f "$PID" ]] || { echo "No recorded service PID"; exit 0; }
P="$(cat "$PID")"
if kill -0 "$P" 2>/dev/null; then kill "$P"; fi
rm -f "$PID"
