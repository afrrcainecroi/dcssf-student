#!/usr/bin/env bash
# Verification harness for Franco to run after image creation. Not run by preparation.
set -Eeuo pipefail
IMAGE="${DCSSF_IMAGE:-francoarcieri/dcssf:07.05-slim}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPORT="${DCSSF_VERIFY_REPORT:-$ROOT/student-image-verification-$(date -u +%Y%m%dT%H%M%SZ).txt}"
FUNCTIONAL=0
case "${1:-}" in --functional) FUNCTIONAL=1 ;; "") ;; *) echo "Usage: $0 [--functional]" >&2; exit 2 ;; esac
docker image inspect "$IMAGE" >/dev/null 2>&1 || { echo "Missing image: $IMAGE" >&2; exit 2; }
NAME="dcssf-slim-verify-$(date -u +%Y%m%dT%H%M%SZ)-$$"
WAF_NAME="$NAME-waf"
TMP="${TMPDIR:-/tmp}/$NAME"
mkdir -m 700 "$TMP"
VERIFY_CREATED=0
WAF_CREATED=0
cleanup() {
  if (( WAF_CREATED )); then docker rm -f "$WAF_NAME" >/dev/null 2>&1 || true; fi
  if (( VERIFY_CREATED )); then docker rm -f "$NAME" >/dev/null 2>&1 || true; fi
}
trap cleanup EXIT INT TERM
fail=0
exec > >(tee "$REPORT") 2>&1

echo "Image=$IMAGE"
echo "Time=$(date -u +%FT%TZ)"
echo "Report=$REPORT"
docker image inspect "$IMAGE" --format 'ImageID={{.Id}} SizeBytes={{.Size}} Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} User={{.Config.User}} Workdir={{.Config.WorkingDir}} Volumes={{json .Config.Volumes}}'
docker create --name "$NAME" --entrypoint /bin/sh "$IMAGE" -c 'sleep 300' >/dev/null
VERIFY_CREATED=1
docker start "$NAME" >/dev/null
echo "PASS: container starts without --gpus / NVIDIA runtime request"
check() { local label="$1"; shift; if "$@"; then echo "PASS: $label"; else echo "FAIL: $label"; fail=1; fi; }
check "Guile executable exists" docker exec "$NAME" sh -c 'command -v guile >/dev/null'
check "/va exists and is executable" docker exec "$NAME" test -x /va
check "nn.scm exists" docker exec "$NAME" sh -c 'find / -type f -name nn.scm -print -quit 2>/dev/null | grep -q .'
check "CUDA 12.1 runtime tree exists" docker exec "$NAME" test -d /usr/local/cuda-12.1
check "ZED runtime tree exists" docker exec "$NAME" test -d /usr/local/zed

echo "== Presence inventory (presence does not prove loading or GPU operation) =="
docker exec "$NAME" sh -c 'find /usr/local/cuda-12.1 /usr/local/zed /usr/local/lib /usr/lib /usr/local/mtfa-guile-libs /new_devs/usr/local/mtfa-guile-libs -type f \( -name "libcuda.so*" -o -name "libcudart.so*" -o -name "libcublas.so*" -o -name "libsl_zed.so*" -o -name "libopencv*.so*" -o -name "*mtfa*.so*" \) -print 2>/dev/null | sort' | tee "$TMP/library-presence.txt"
for pattern in libcudart.so libsl_zed.so mtfa; do
  if grep -Fq "$pattern" "$TMP/library-presence.txt"; then echo "PRESENT: $pattern"; else echo "MISSING: $pattern"; fail=1; fi
done

echo "== Loader paths and Scheme module paths =="
docker exec "$NAME" sh -c 'printf "LD_LIBRARY_PATH=%s\\nGUILE_LOAD_PATH=%s\\nGUILE_LOAD_COMPILED_PATH=%s\\n" "$LD_LIBRARY_PATH" "$GUILE_LOAD_PATH" "$GUILE_LOAD_COMPILED_PATH"; (ldconfig -p 2>/dev/null || true) | grep -Ei "cuda|cudart|zed|mtfa|opencv" || true; find /usr/local/mtfa-guile-libs /usr/share/guile/site -maxdepth 4 -type f -name "*.scm" -print 2>/dev/null | head -150 || true'
echo "== Guile module loading (dynamic load test, not GPU operation) =="
for module in '(mtfa nn)' '(mtfa opencv)' '(mtfa va)' '(mtfa utils)'; do
  echo "MODULE $module"
  if docker exec "$NAME" guile -c "(use-modules $module)"; then echo "LOADABLE: $module"; else echo "NOT LOADABLE: $module"; fail=1; fi
done

echo "== nn.scm and native dependency evidence =="
docker exec "$NAME" sh -c 'p=$(find / -type f -name nn.scm -print -quit 2>/dev/null); test -n "$p" && { echo "nn.scm=$p"; sed -n "1,80p" "$p"; }; find /usr/local/lib /usr/lib /new_devs/usr/local/mtfa-guile-libs /usr/local/mtfa-guile-libs -type f \( -name "*mtfa*.so*" -o -name "*opencv*.so*" -o -name "*zed*.so*" \) -print 2>/dev/null | sort'
echo "== /va smoke invocation =="
if (( FUNCTIONAL )); then
  echo "== Starting /va against internal WAF fixture =="
  docker create --name "$WAF_NAME" --network host --mount "type=bind,src=$ROOT/waf,dst=/lab" --workdir /lab --entrypoint /va "$IMAGE" internal.conf >/dev/null
  WAF_CREATED=1
  docker start -d "$WAF_NAME"
  ready=0
  for _ in {1..30}; do
    if curl --noproxy '*' -fsS --max-time 1 http://127.0.0.1:32456/ >/dev/null 2>&1; then ready=1; break; fi
    sleep 1
  done
  if (( ! ready )); then echo "FAIL: /va internal WAF did not become reachable"; fail=1
  else
    echo "PASS: /va started and internal WAF endpoint is reachable"
    for suite in run-tests.sh run-shared-values-v3.sh run-typed-expressions-v3.sh run-http-parity.sh; do
      echo "== Functional suite: $suite =="
      if ! (cd "$ROOT" && DCSSF_IMAGE="$IMAGE" "$ROOT/scripts/$suite"); then echo "FAIL: $suite"; fail=1; else echo "PASS: $suite"; fi
    done
  fi
  docker rm -f "$WAF_NAME" >/dev/null 2>&1 || true
  WAF_CREATED=0
else
  echo "Functional tests not run. Use --functional to start /va and run V2, V3, WAF/IDS/IPS suites."
fi
echo "V2 / WAF suite: cd '$ROOT' && DCSSF_IMAGE='$IMAGE' ./scripts/run-tests.sh"
echo "V3 shared values: DCSSF_IMAGE='$IMAGE' ./scripts/run-shared-values-v3.sh"
echo "V3 typed expressions: DCSSF_IMAGE='$IMAGE' ./scripts/run-typed-expressions-v3.sh"
echo "WAF/IDS/IPS parity: DCSSF_IMAGE='$IMAGE' ./scripts/run-http-parity.sh"
echo "Suite results, not presence checks, establish functional compatibility."
echo "== GPU capability =="
if docker exec "$NAME" sh -c 'command -v nvidia-smi >/dev/null 2>&1'; then echo "NVIDIA utilities present; this run did not request a GPU, device operation is NOT established."; else echo "No NVIDIA utility in no-GPU run; GPU operation remains UNTESTED."; fi
echo "GPU qualification requires a compatible host and a later explicit docker run --gpus all."
docker stop "$NAME" >/dev/null
echo "RESULT=$([[ $fail == 0 ]] && echo PASS_STATIC_AND_LOADABILITY || echo FAIL_REVIEW_REQUIRED)"
echo "Report saved: $REPORT"
exit "$fail"
