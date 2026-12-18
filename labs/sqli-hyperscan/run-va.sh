#!/usr/bin/env bash
set -euo pipefail
LAB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DIST_ROOT="$(cd "$LAB_DIR/../.." && pwd)"
source "$DIST_ROOT/scripts/python-env.sh"
NAME=dcssf-lab-sqli-hyperscan
IMAGE="${DCSSF_IMAGE:-francoarcieri/dcssf:07.05}"
GUILE_LOAD_PATH="${DCSSF_GUILE_LOAD_PATH:-/new_devs/usr/local/mtfa-guile-libs/share/guile/site/3.0/}"
GUILE_LOAD_COMPILED_PATH="${DCSSF_GUILE_LOAD_COMPILED_PATH:-/new_devs/usr/local/mtfa-guile-libs/}"
LD_LIBRARY_PATH="${DCSSF_LD_LIBRARY_PATH:-/new_devs/usr/local/mtfa-guile-libs/lib/:/new_devs/usr/local/shared/lib/}"
command -v docker >/dev/null 2>&1 || { echo "Docker è necessario." >&2; exit 2; }
[[ "$(uname -s)" == Linux ]] || { echo "Il laboratorio usa host networking Docker su Linux." >&2; exit 2; }
docker image inspect "$IMAGE" >/dev/null 2>&1 || { echo "Immagine mancante: $IMAGE; usare check-runtime-image.sh e la preparazione Manuale professionale di cybersecurity." >&2; exit 2; }
docker container inspect "$NAME" >/dev/null 2>&1 && { echo "Container $NAME già presente; fermarlo con stop-va.sh." >&2; exit 1; }
"$PYTHON" - <<'PY'
import socket
for port in (32680,32681,32682,32685,32686,32687,32688):
    s=socket.socket()
    try: s.bind(("127.0.0.1",port))
    except OSError: raise SystemExit(f"Porta DCSSF occupata: 127.0.0.1:{port}")
    finally: s.close()
try:
    with socket.create_connection(("127.0.0.1",32880),.3): pass
except OSError: raise SystemExit("Avvia prima il backend su 127.0.0.1:32880.")
PY
mkdir -p "$LAB_DIR/run/reports"
cd "$DIST_ROOT"
exec docker run --rm --name "$NAME" --label dcssf.training=sqli-hyperscan \
  --network host \
  --workdir /dcssf-test/labs/sqli-hyperscan \
  --mount "type=bind,src=$DIST_ROOT,dst=/dcssf-test,readonly" \
  --mount "type=bind,src=$LAB_DIR/run/reports,dst=/dcssf-test/labs/sqli-hyperscan/run/reports" \
  --env "GUILE_LOAD_PATH=$GUILE_LOAD_PATH" \
  --env "GUILE_LOAD_COMPILED_PATH=$GUILE_LOAD_COMPILED_PATH" \
  --env "LD_LIBRARY_PATH=$LD_LIBRARY_PATH" \
  --entrypoint /va "$IMAGE" lab.conf
