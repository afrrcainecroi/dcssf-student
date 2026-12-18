#!/usr/bin/env bash
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LAB="$(cd "$HERE/.." && pwd)"
OUT="${HS_REPORT_DIR:-$HERE/run/reports}"
BASE="${HS_BASE_URL:-http://127.0.0.1:32680}"
VA_LOG="${HS_VA_LOG:-}"
DB_CASE="${HS_DB_CASE:-valid}"
mkdir -p "$OUT"
command -v curl >/dev/null || { echo "curl is required" >&2; exit 2; }
[[ -r "$LAB/observe.sh" ]] || { echo "fixture observer missing" >&2; exit 2; }
[[ -n "$VA_LOG" && -r "$VA_LOG" ]] || { echo "Set HS_VA_LOG to the operator-captured VA log" >&2; exit 2; }

backend_count() {
  python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["search_requests"])' "$1"
}
request() {
  local name="$1" body="$2" expected_http="$3" expected_status="$4" delta="$5"
  local case_dir="$OUT/$name" code before after logline n_before n_after
  mkdir -p "$case_dir"
  "$LAB/observe.sh" > "$case_dir/backend.before.json"
  before="$(backend_count "$case_dir/backend.before.json")"
  n_before="$(grep -c 'LAB-HS scan status=' "$VA_LOG" || true)"
  code="$(curl --noproxy '*' -sS --max-time 10 -D "$case_dir/response.headers" -o "$case_dir/response.body" -w '%{http_code}' -X POST --data-binary "$body" "$BASE/search")"
  "$LAB/observe.sh" > "$case_dir/backend.after.json"
  after="$(backend_count "$case_dir/backend.after.json")"
  n_after="$(grep -c 'LAB-HS scan status=' "$VA_LOG" || true)"
  if (( n_after > n_before )); then grep 'LAB-HS scan status=' "$VA_LOG" | tail -n 1 > "$case_dir/scan.log"; else : > "$case_dir/scan.log"; fi
  logline="$(cat "$case_dir/scan.log")"
  printf 'http=%s before=%s after=%s scan=%s\n' "$code" "$before" "$after" "$logline" > "$case_dir/result.txt"
  [[ "$code" == "$expected_http" ]] || { echo "$name: HTTP expected $expected_http got $code" >&2; return 1; }
  [[ "$logline" == *"status=$expected_status"* ]] || { echo "$name: scan expected $expected_status; see $case_dir/scan.log" >&2; return 1; }
  [[ "$after" -eq "$((before + delta))" ]] || { echo "$name: backend delta expected $delta got $((after-before))" >&2; return 1; }
  if (( delta == 1 )); then grep -q '"ok": true' "$case_dir/response.body" || { echo "$name: forwarded backend response missing" >&2; return 1; }; fi
  echo "PASS $name HTTP=$code scan=$expected_status backend_delta=$delta"
}

case "$DB_CASE" in
  valid)
    n_before="$(grep -c 'LAB-HS prepare status=' "$VA_LOG" || true)"
    code="$(curl --noproxy '*' -sS --max-time 30 -D "$OUT/preflight.headers" -o "$OUT/preflight.body" -w '%{http_code}' "$BASE/__lab/prepare")"
    n_after="$(grep -c 'LAB-HS prepare status=' "$VA_LOG" || true)"
    if (( n_after > n_before )); then grep 'LAB-HS prepare status=' "$VA_LOG" | tail -n 1 > "$OUT/preflight.log"; else : > "$OUT/preflight.log"; fi
    [[ -s "$OUT/preflight.log" ]] || { echo "preflight status log did not advance" >&2; exit 1; }
    [[ "$code" == 200 ]] || { echo "preflight expected 200 got $code; see $OUT/preflight.log" >&2; exit 1; }
    grep -q 'status=SUCCESS_NO_MATCH' "$OUT/preflight.log" || { echo "prepare status mismatch; see $OUT/preflight.log" >&2; exit 1; }
    echo "PASS preflight HTTP=200 prepare=SUCCESS_NO_MATCH (prepared, not a scan result)"
    while IFS= read -r row; do
      id="$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["id"])' "$row")"
      body="$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["body"], end="")' "$row")"
      exp_status="$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["expected_status"])' "$row")"
      exp_http="$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["http"])' "$row")"
      exp_delta="$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["backend_delta"])' "$row")"
      request "$id" "$body" "$exp_http" "$exp_status" "$exp_delta"
    done < "$HERE/cases.jsonl"
    ;;
  missing|corrupt)
    n_before="$(grep -c 'LAB-HS prepare status=' "$VA_LOG" || true)"
    code="$(curl --noproxy '*' -sS --max-time 10 -D "$OUT/preflight.headers" -o "$OUT/preflight.body" -w '%{http_code}' "$BASE/__lab/prepare")"
    n_after="$(grep -c 'LAB-HS prepare status=' "$VA_LOG" || true)"
    if (( n_after > n_before )); then grep 'LAB-HS prepare status=' "$VA_LOG" | tail -n 1 > "$OUT/preflight.log"; else : > "$OUT/preflight.log"; fi
    [[ -s "$OUT/preflight.log" ]] || { echo "preflight status log did not advance" >&2; exit 1; }
    [[ "$code" == 503 ]] || { echo "preflight expected 503 got $code" >&2; exit 1; }
    if [[ "$DB_CASE" == missing ]]; then grep -q 'PROFILE_NOT_FOUND' "$OUT/preflight.log"; else grep -q 'DESERIALIZE_ERROR\|INCOMPATIBLE_DATABASE' "$OUT/preflight.log"; fi
    "$LAB/observe.sh" > "$OUT/backend.before.json"
    before="$(backend_count "$OUT/backend.before.json")"
    n_before="$(grep -c 'PROFILE_NOT_PREPARED' "$VA_LOG" || true)"
    code="$(curl --noproxy '*' -sS --max-time 10 -D "$OUT/search.headers" -o "$OUT/search.body" -w '%{http_code}' -X POST --data-binary 'q=catalog' "$BASE/search")"
    "$LAB/observe.sh" > "$OUT/backend.after.json"
    after="$(backend_count "$OUT/backend.after.json")"
    n_after="$(grep -c 'PROFILE_NOT_PREPARED' "$VA_LOG" || true)"
    if (( n_after > n_before )); then grep 'PROFILE_NOT_PREPARED' "$VA_LOG" | tail -n 1 > "$OUT/scan.log"; else : > "$OUT/scan.log"; fi
    [[ "$code" == 403 && "$before" == "$after" ]] || { echo "fail-closed scan mismatch: HTTP=$code backend $before->$after" >&2; exit 1; }
    [[ -s "$OUT/scan.log" ]] || { echo "missing PROFILE_NOT_PREPARED scan evidence" >&2; exit 1; }
    echo "PASS $DB_CASE preflight=503 scan=403 backend_delta=0"
    ;;
  *) echo "HS_DB_CASE must be valid, missing, or corrupt" >&2; exit 2 ;;
esac
