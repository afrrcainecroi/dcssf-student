#!/usr/bin/env bash
set -euo pipefail
LAB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DIST_ROOT="$(cd "$LAB_DIR/../.." && pwd)"
source "$DIST_ROOT/scripts/python-env.sh"
"$PYTHON" - <<'PY'
import socket
ports=(32680,32681,32682,32685,32686,32687,32688,32880)
busy=[]
for port in ports:
    s=socket.socket(); s.settimeout(.2)
    try:
        if s.connect_ex(("127.0.0.1",port))==0: busy.append(port)
    finally: s.close()
if busy:
    print("PORTS_BUSY " + ",".join(map(str,busy)))
    raise SystemExit(1)
print("PORTS_FREE")
PY
