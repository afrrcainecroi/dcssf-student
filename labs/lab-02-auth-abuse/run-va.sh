#!/usr/bin/env bash
set -euo pipefail
_TEST_SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
_TEST_ROOT="$_TEST_SCRIPT_DIR"
while [[ ! -f "$_TEST_ROOT/scripts/python-env.sh" && "$_TEST_ROOT" != / ]]; do _TEST_ROOT="$(dirname "$_TEST_ROOT")"; done
source "$_TEST_ROOT/scripts/python-env.sh"
unset _TEST_SCRIPT_DIR _TEST_ROOT
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NAME="dcssf-lab02-auth-abuse"
IMAGE="${DCSSF_IMAGE:-francoarcieri/dcssf:07.05}"
CONF="${1:-config/protected.conf}"
case "$CONF" in config/baseline.conf|config/protected.conf) ;; *) echo "Use config/baseline.conf or config/protected.conf" >&2; exit 2;; esac
GUILE_LOAD_PATH="${DCSSF_GUILE_LOAD_PATH:-/new_devs/usr/local/mtfa-guile-libs/share/guile/site/3.0/}"
GUILE_LOAD_COMPILED_PATH="${DCSSF_GUILE_LOAD_COMPILED_PATH:-/new_devs/usr/local/mtfa-guile-libs/}"
LD_LIBRARY_PATH="${DCSSF_LD_LIBRARY_PATH:-/new_devs/usr/local/mtfa-guile-libs/lib/:/new_devs/usr/local/shared/lib/}"
command -v docker >/dev/null 2>&1 || { echo "docker CLI required" >&2; exit 2; }
[[ "$(uname -s)" == Linux ]] || { echo "requires Linux Docker host networking" >&2; exit 2; }
[[ -f "$ROOT/enterprise.scm" && -f "$ROOT/$CONF" ]] || { echo "lab config/bootstrap missing" >&2; exit 2; }
POLICY="$ROOT/policies/$( [[ "$CONF" == config/baseline.conf ]] && echo baseline || echo protected ).ars"
[[ -f "$POLICY" ]] || { echo "missing $POLICY; author it or install the instructor reference policy" >&2; exit 2; }
docker image inspect "$IMAGE" >/dev/null
PREFLIGHT='test -x /va && test -r /lab/enterprise.scm && test -d "${GUILE_LOAD_PATH%/}" && test -r "${GUILE_LOAD_COMPILED_PATH%/}/mtfa/eis.go" && test -r "${GUILE_LOAD_COMPILED_PATH%/}/mtfa/va.go"'
docker run --rm --entrypoint /bin/sh \
  --mount "type=bind,src=$ROOT,dst=/lab,readonly" \
  --env "GUILE_LOAD_PATH=$GUILE_LOAD_PATH" \
  --env "GUILE_LOAD_COMPILED_PATH=$GUILE_LOAD_COMPILED_PATH" \
  --env "LD_LIBRARY_PATH=$LD_LIBRARY_PATH" "$IMAGE" -ec "$PREFLIGHT"
docker container inspect "$NAME" >/dev/null 2>&1 && { echo "Container $NAME already exists; stop it first" >&2; exit 1; }
"$PYTHON" - "$ROOT" <<'PY'
import socket,sys
for port in (32693,32694,61311,61315,61316,61317,61318):
 s=socket.socket(); s.settimeout(.2)
 try:
  if s.connect_ex(("127.0.0.1",port))==0: raise SystemExit(f"port {port} occupied")
 finally: s.close()
if socket.create_connection(("127.0.0.1",32802),.5): pass
PY
trap 'docker stop --time 5 "$NAME" >/dev/null 2>&1 || true' EXIT INT TERM
cd "$ROOT"
docker run --rm --name "$NAME" --net host \
  --mount "type=bind,src=$ROOT,dst=/lab" --workdir /lab \
  --env "GUILE_LOAD_PATH=$GUILE_LOAD_PATH" \
  --env "GUILE_LOAD_COMPILED_PATH=$GUILE_LOAD_COMPILED_PATH" \
  --env "LD_LIBRARY_PATH=$LD_LIBRARY_PATH" \
  --entrypoint /va "$IMAGE" "$CONF"
