#!/usr/bin/env bash
set -euo pipefail
_TEST_SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
_TEST_ROOT="$_TEST_SCRIPT_DIR"
while [[ ! -f "$_TEST_ROOT/scripts/python-env.sh" && "$_TEST_ROOT" != / ]]; do _TEST_ROOT="$(dirname "$_TEST_ROOT")"; done
source "$_TEST_ROOT/scripts/python-env.sh"
unset _TEST_SCRIPT_DIR _TEST_ROOT
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NAME="dcssf-ti-007-atomic-va"
IMAGE="${DCSSF_IMAGE:-francoarcieri/dcssf:07.05}"
GUILE_LOAD_PATH="${DCSSF_GUILE_LOAD_PATH:-/new_devs/usr/local/mtfa-guile-libs/share/guile/site/3.0/}"
GUILE_LOAD_COMPILED_PATH="${DCSSF_GUILE_LOAD_COMPILED_PATH:-/new_devs/usr/local/mtfa-guile-libs/}"
LD_LIBRARY_PATH="${DCSSF_LD_LIBRARY_PATH:-/new_devs/usr/local/mtfa-guile-libs/lib/:/new_devs/usr/local/shared/lib/}"

command -v docker >/dev/null 2>&1 || { echo "docker CLI unavailable" >&2; exit 2; }
[[ "$(uname -s)" == Linux ]] || { echo "Lab requires Linux Docker host networking." >&2; exit 2; }
docker container inspect "$NAME" >/dev/null 2>&1 && { echo "Refusing to reuse existing container $NAME." >&2; exit 1; }
docker image inspect "$IMAGE" >/dev/null 2>&1 || { echo "Image $IMAGE unavailable; no pull is attempted." >&2; exit 2; }
for file in atomic.conf atomic.ars atomic.scm; do
  [[ -r "$ROOT/$file" ]] || { echo "Missing lab file $file" >&2; exit 2; }
done
for port in 32981 32982 32983 32984 32985 32986 32987; do
  "$PYTHON" - "$port" <<'PY' || { echo "VA/control port $port is occupied." >&2; exit 1; }
import socket, sys
s = socket.socket(); s.settimeout(.2)
try: sys.exit(1 if s.connect_ex(("127.0.0.1", int(sys.argv[1]))) == 0 else 0)
finally: s.close()
PY
done
mkdir -p "$ROOT/run/reports" "$ROOT/run/backends"
docker run --rm --entrypoint /bin/sh \
  --mount "type=bind,src=$ROOT,dst=/lab" --workdir /lab \
  --env "GUILE_LOAD_PATH=$GUILE_LOAD_PATH" \
  --env "GUILE_LOAD_COMPILED_PATH=$GUILE_LOAD_COMPILED_PATH" \
  --env "LD_LIBRARY_PATH=$LD_LIBRARY_PATH" "$IMAGE" -ec \
  'test -x /va && test -r /lab/atomic.conf && test -r /lab/atomic.ars && test -r /lab/atomic.scm && sha256sum /va'

exec docker run --ulimit nofile=8192:8192 --rm --name "$NAME" \
  --label dcssf.ti-007-atomic.lab=true --net host \
  --mount "type=bind,src=$ROOT,dst=/lab" --workdir /lab \
  --env "GUILE_LOAD_PATH=$GUILE_LOAD_PATH" \
  --env "GUILE_LOAD_COMPILED_PATH=$GUILE_LOAD_COMPILED_PATH" \
  --env "LD_LIBRARY_PATH=$LD_LIBRARY_PATH" --entrypoint /va "$IMAGE" atomic.conf
