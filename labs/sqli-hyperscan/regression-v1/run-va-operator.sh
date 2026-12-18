#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LAB="$(cd "$HERE/.." && pwd)"
DIST_ROOT="$(cd "$LAB/../.." && pwd)"
IMAGE=francoarcieri/dcssf:07.05
NAME=dcssf-lab-sqli-hs-regression
GUILE_LOAD_PATH="${DCSSF_GUILE_LOAD_PATH:-/new_devs/usr/local/mtfa-guile-libs/share/guile/site/3.0/}"
GUILE_LOAD_COMPILED_PATH="${DCSSF_GUILE_LOAD_COMPILED_PATH:-/new_devs/usr/local/mtfa-guile-libs/}"
LD_LIBRARY_PATH="${DCSSF_LD_LIBRARY_PATH:-/new_devs/usr/local/mtfa-guile-libs/lib/:/new_devs/usr/local/shared/lib/}"
command -v docker >/dev/null || { echo "Docker is required" >&2; exit 2; }
[[ "$(uname -s)" == Linux ]] || { echo "This test image uses Linux host networking" >&2; exit 2; }
docker image inspect "$IMAGE" >/dev/null 2>&1 || { echo "Required runtime image unavailable: $IMAGE" >&2; exit 2; }
docker container inspect "$NAME" >/dev/null 2>&1 && { echo "Container name already exists; inspect it, do not stop it automatically" >&2; exit 1; }
python3 - <<'PY'
import socket
for port in (32680, 32681, 32682, 32685, 32686, 32687, 32688):
    sock = socket.socket()
    try:
        sock.bind(("127.0.0.1", port))
    except OSError:
        raise SystemExit(f"Fixture VA port busy: 127.0.0.1:{port}; do not stop unknown processes")
    finally:
        sock.close()
try:
    with socket.create_connection(("127.0.0.1", 32880), .3):
        pass
except OSError:
    raise SystemExit("Start the synthetic backend first with labs/sqli-hyperscan/start-services.sh")
PY
if [[ ! -r "$HERE/teaching.hdb" ]]; then
  echo "teaching.hdb is not prepared; see regression-v1/README.md. No fallback database will be substituted." >&2
  exit 2
fi
mkdir -p "$LAB/run/reports" "$HERE/run/reports"
cd "$DIST_ROOT"
exec docker run --rm --name "$NAME" --label dcssf.training=sqli-hyperscan-regression \
  --network host --workdir /dcssf-test/labs/sqli-hyperscan \
  --mount "type=bind,src=$DIST_ROOT,dst=/dcssf-test,readonly" \
  --mount "type=bind,src=$LAB/run/reports,dst=/dcssf-test/labs/sqli-hyperscan/run/reports" \
  --env "GUILE_LOAD_PATH=$GUILE_LOAD_PATH" \
  --env "GUILE_LOAD_COMPILED_PATH=$GUILE_LOAD_COMPILED_PATH" \
  --env "LD_LIBRARY_PATH=$LD_LIBRARY_PATH" \
  --entrypoint /va "$IMAGE" lab.conf
