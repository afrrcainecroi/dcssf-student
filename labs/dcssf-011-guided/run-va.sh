#!/usr/bin/env bash
set -euo pipefail
_TEST_SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
_TEST_ROOT="$_TEST_SCRIPT_DIR"
while [[ ! -f "$_TEST_ROOT/scripts/python-env.sh" && "$_TEST_ROOT" != / ]]; do _TEST_ROOT="$(dirname "$_TEST_ROOT")"; done
source "$_TEST_ROOT/scripts/python-env.sh"
unset _TEST_SCRIPT_DIR _TEST_ROOT
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NAME="dcssf-guided-011a-va"
IMAGE="${DCSSF_IMAGE:-francoarcieri/dcssf:07.05}"
GUILE_LOAD_PATH="${DCSSF_GUILE_LOAD_PATH:-/new_devs/usr/local/mtfa-guile-libs/share/guile/site/3.0/}"
GUILE_LOAD_COMPILED_PATH="${DCSSF_GUILE_LOAD_COMPILED_PATH:-/new_devs/usr/local/mtfa-guile-libs/}"
LD_LIBRARY_PATH="${DCSSF_LD_LIBRARY_PATH:-/new_devs/usr/local/mtfa-guile-libs/lib/:/new_devs/usr/local/shared/lib/}"

if ! command -v docker >/dev/null 2>&1; then echo "docker CLI not found" >&2; exit 2; fi
if [[ "$(uname -s)" != Linux ]]; then echo "This lab requires Linux Docker host networking (--net host)." >&2; exit 2; fi
if docker container inspect "$NAME" >/dev/null 2>&1; then
  LABEL="$(docker container inspect --format '{{ index .Config.Labels "dcssf.guided-lab" }}' "$NAME")"
  if [[ "$LABEL" == doc-011a ]]; then echo "Lab container $NAME already exists; run stop-va.sh." >&2; else echo "Container name $NAME is owned by another workload; refusing to touch it." >&2; fi
  exit 1
fi
docker image inspect "$IMAGE" >/dev/null 2>&1 || {
  echo "Required image $IMAGE is not present. Pull it explicitly before qualification." >&2
  exit 2
}
[[ -f "$ROOT/enterprise.conf" && -f "$ROOT/enterprise.ars" && -f "$ROOT/enterprise.scm" ]] || { echo "enterprise.conf/enterprise.ars/enterprise.scm missing" >&2; exit 2; }
for port in 32781 32782; do
  "$PYTHON" - "$port" <<'PY' || { echo "Backend not accepting loopback connections on port $port; start-services.sh first." >&2; exit 2; }
import socket, sys
s=socket.create_connection(("127.0.0.1", int(sys.argv[1])), timeout=.5)
s.close()
PY
done
for port in 32681 32682 61280 61285 61286 61287 61288; do
  if "$PYTHON" - "$port" <<'PYPORT'
import socket, sys
s=socket.socket(); s.settimeout(.2)
try: sys.exit(1 if s.connect_ex(("127.0.0.1",int(sys.argv[1]))) == 0 else 0)
finally: s.close()
PYPORT
  then :; else echo "VA/control port $port is already occupied." >&2; exit 1; fi
done
mkdir -p "$ROOT/run/reports"
# Check required image and lab files without launching /va or assuming library-directory contents.
PREFLIGHT_SCRIPT='
test -x /va || { echo "missing executable /va" >&2; exit 1; }
test -r /lab/enterprise.conf || { echo "missing /lab/enterprise.conf" >&2; exit 1; }
test -r /lab/enterprise.ars || { echo "missing /lab/enterprise.ars" >&2; exit 1; }
test -r /lab/enterprise.scm || { echo "missing /lab/enterprise.scm" >&2; exit 1; }
test -d "${GUILE_LOAD_PATH%/}" || { echo "GUILE_LOAD_PATH missing" >&2; exit 1; }
test -r "${GUILE_LOAD_COMPILED_PATH%/}/mtfa/eis.go" || { echo "installed eis.go missing from compiled Guile path" >&2; exit 1; }
test -r "${GUILE_LOAD_COMPILED_PATH%/}/mtfa/va.go" || { echo "installed va.go missing from compiled Guile path" >&2; exit 1; }
'
docker run --rm --entrypoint /bin/sh \
  --mount "type=bind,src=$ROOT,dst=/lab" \
  --workdir /lab \
  --env "GUILE_LOAD_PATH=$GUILE_LOAD_PATH" \
  --env "GUILE_LOAD_COMPILED_PATH=$GUILE_LOAD_COMPILED_PATH" \
  --env "LD_LIBRARY_PATH=$LD_LIBRARY_PATH" \
  "$IMAGE" -ec "$PREFLIGHT_SCRIPT"
cleanup() {
  if docker container inspect "$NAME" >/dev/null 2>&1; then
    LABEL="$(docker container inspect --format '{{ index .Config.Labels "dcssf.guided-lab" }}' "$NAME" 2>/dev/null || true)"
    if [[ "$LABEL" == doc-011a ]]; then docker stop --time 5 "$NAME" >/dev/null || true; fi
  fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
cd "$ROOT"
docker run --ulimit nofile=8192:8192 --rm --name "$NAME" \
  --label dcssf.guided-lab=doc-011a \
  --net host \
  --mount "type=bind,src=$ROOT,dst=/lab" \
  --workdir /lab \
  --env "GUILE_LOAD_PATH=$GUILE_LOAD_PATH" \
  --env "GUILE_LOAD_COMPILED_PATH=$GUILE_LOAD_COMPILED_PATH" \
  --env "LD_LIBRARY_PATH=$LD_LIBRARY_PATH" \
  --entrypoint /va "$IMAGE" enterprise.conf
