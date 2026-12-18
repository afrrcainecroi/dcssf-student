#!/usr/bin/env bash
set -euo pipefail
_TEST_SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
_TEST_ROOT="$_TEST_SCRIPT_DIR"
while [[ ! -f "$_TEST_ROOT/scripts/python-env.sh" && "$_TEST_ROOT" != / ]]; do _TEST_ROOT="$(dirname "$_TEST_ROOT")"; done
source "$_TEST_ROOT/scripts/python-env.sh"
unset _TEST_SCRIPT_DIR _TEST_ROOT
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NAME="dcssf-training-first-page"
IMAGE="${DCSSF_IMAGE:-francoarcieri/dcssf:07.05}"
GUILE_LOAD_PATH="${DCSSF_GUILE_LOAD_PATH:-/new_devs/usr/local/mtfa-guile-libs/share/guile/site/3.0/}"
GUILE_LOAD_COMPILED_PATH="${DCSSF_GUILE_LOAD_COMPILED_PATH:-/new_devs/usr/local/mtfa-guile-libs/}"
LD_LIBRARY_PATH="${DCSSF_LD_LIBRARY_PATH:-/new_devs/usr/local/mtfa-guile-libs/lib/:/new_devs/usr/local/shared/lib/}"
command -v docker >/dev/null 2>&1 || { echo "Docker è necessario." >&2; exit 2; }
[[ "$(uname -s)" == Linux ]] || { echo "Il laboratorio usa il networking host di Docker su Linux." >&2; exit 2; }
docker image inspect "$IMAGE" >/dev/null 2>&1 || { echo "Immagine mancante: $IMAGE (vedi scripts/pull-runtime-image.sh oppure load-runtime-image.sh)." >&2; exit 2; }
if docker container inspect "$NAME" >/dev/null 2>&1; then
  owner="$(docker container inspect --format '{{ index .Config.Labels "dcssf.training" }}' "$NAME" 2>/dev/null || true)"
  if [[ "$owner" == "first-page" ]]; then echo "DCSSF è già avviato; usa stop-dcssf.sh." >&2
  else echo "Nome container occupato da un altro servizio; non modificato." >&2; fi
  exit 1
fi
"$PYTHON" - "$ROOT" <<'PY'
import socket, sys
root=sys.argv[1]
try:
    with socket.create_connection(("127.0.0.1",35410),timeout=.5): pass
except OSError:
    raise SystemExit("Backend non raggiungibile su 127.0.0.1:35410; avvia prima start-backend.sh.")
for port in (35400,35401,35402,35405,35406,35407,35408):
    sock=socket.socket()
    try: sock.bind(("127.0.0.1",port))
    except OSError: raise SystemExit(f"Porta DCSSF occupata: 127.0.0.1:{port}; nessun processo è stato fermato.")
    finally: sock.close()
PY
mkdir -p "$ROOT/run/reports"
cd "$ROOT"
exec docker run --rm --name "$NAME" --label dcssf.training=first-page \
  --network host \
  --mount "type=bind,src=$ROOT,dst=/lab" --workdir /lab \
  --env "GUILE_LOAD_PATH=$GUILE_LOAD_PATH" \
  --env "GUILE_LOAD_COMPILED_PATH=$GUILE_LOAD_COMPILED_PATH" \
  --env "LD_LIBRARY_PATH=$LD_LIBRARY_PATH" \
  --entrypoint /va "$IMAGE" enterprise.conf
