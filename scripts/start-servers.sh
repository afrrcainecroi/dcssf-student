#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PIDS="$ROOT/logs/servers.pids"
if [[ -f "$PIDS" ]]; then "$ROOT/scripts/stop-servers.sh"; fi
: > "$ROOT/logs/auth.log"; : > "$ROOT/logs/app.log"
python3 "$ROOT/servers/server1.py" >>"$ROOT/logs/auth.stdout" 2>&1 & p1=$!
python3 "$ROOT/servers/server2.py" >>"$ROOT/logs/app.stdout" 2>&1 & p2=$!
printf '%s\n%s\n' "$p1" "$p2" > "$PIDS"
for port in 5000 5001; do
  for _ in {1..30}; do
    if python3 -c "import socket;s=socket.create_connection(('127.0.0.1',$port),.2);s.close()" 2>/dev/null; then break; fi
    sleep .1
  done
  python3 -c "import socket;s=socket.create_connection(('127.0.0.1',$port),.5);s.close()"
done
echo "fixture servers listening on 127.0.0.1:5000,5001"
