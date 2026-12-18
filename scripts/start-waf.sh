#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NAME=dcssf-waf-internal-lab
if docker container inspect "$NAME" >/dev/null 2>&1; then
  echo "Container $NAME already exists; use scripts/stop-waf.sh first." >&2
  exit 1
fi
IMAGE="${DCSSF_IMAGE:-francoarcieri/dcssf:07.05}"
VA_BIN="${DCSSF_VA_BIN:-/va}"
WAF_CONFIG="${DCSSF_WAF_CONFIG:-internal.conf}"
if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
  echo "Required internal-test image $IMAGE is unavailable; run: docker pull $IMAGE" >&2
  exit 1
fi
mkdir -p "$ROOT/waf/internal-report" "$ROOT/waf/qualification-report"
cd "$ROOT/waf"
exec docker run --ulimit nofile=8192:8192 --rm --name "$NAME" --label dcssf.waf.internal-lab=true \
  --network host \
  --mount "type=bind,src=$ROOT/waf,dst=/lab" \
  --workdir /lab \
  --env HS_RUN_BENCH --env HS_DB_ARTIFACT --env HS_CORRUPT_DB_ARTIFACT \
  --env HS_PROFILE --env HS_SETS --env HS_REGEX --env HS_SAMPLES --env HS_WORKERS --env HS_NEEDLE \
  --entrypoint "$VA_BIN" "$IMAGE" "$WAF_CONFIG"
