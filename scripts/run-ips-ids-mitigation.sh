#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$ROOT/scripts/report-wait.sh"
BASE="${DCSSF_BASE_URL:-http://127.0.0.1:32456}"
REPORT="$ROOT/waf/internal-report/ips_quarantine_lab_report"
AUTH_LOG="$ROOT/logs/auth.log"
BODY="${TMPDIR:-/tmp}/dcssf-ips-mitigation.body"
mkdir -p "$ROOT/logs"
[[ -f "$AUTH_LOG" ]] || touch "$AUTH_LOG"

request() {
  curl --noproxy '*' -sS --max-time 8 -o "$BODY" -w '%{http_code}' "$@"
}
expect() {
  local status="$1" body="$2" actual
  shift 2
  actual="$(request "$@")"
  [[ "$actual" == "$status" ]] && grep -Fxq "$body" "$BODY" || {
    echo "expected HTTP $status body '$body', got HTTP $actual" >&2
    cat "$BODY" >&2 || true
    exit 1
  }
}

expect 200 IPS-LAB-RESET -X GET "$BASE/ips-lab/reset"
# server1.py logs the raw HTTP path, including the query string.
protected_path='AUTH|REQ|anonymous|GET|/ips-lab/protected?client=lab-client|TX-ANONYMOUS-001'
before="$(grep -Fc "$protected_path" "$AUTH_LOG" || true)"
# Before the IDS signal, the request follows the ordinary server1 route.
expect 200 AUTH_NOT_FOUND -X GET "$BASE/ips-lab/protected?client=lab-client"
after="$(grep -Fc "$protected_path" "$AUTH_LOG" || true)"
[[ "$after" -eq "$((before + 1))" ]] || { echo "baseline request did not reach AUTH" >&2; exit 1; }

rm -f "$REPORT"
observe_path='AUTH|REQ|anonymous|GET|/ips-lab/observe?client=lab-client|TX-ANONYMOUS-001'
obs_before="$(grep -Fc "$observe_path" "$AUTH_LOG" || true)"
expect 200 AUTH_NOT_FOUND -X GET "$BASE/ips-lab/observe?client=lab-client"
obs_after="$(grep -Fc "$observe_path" "$AUTH_LOG" || true)"
[[ "$obs_after" -eq "$((obs_before + 1))" ]] || { echo "observation request did not reach AUTH" >&2; exit 1; }
if ! wait_for_report "$REPORT" 3000 nonempty; then
  echo "IDS did not publish its quarantine report within 3 seconds" >&2; exit 1
fi
grep -Fxq 'IPS-LAB-QUARANTINE-SET' "$REPORT" || { echo "unexpected IDS report" >&2; exit 1; }

before_block="$(grep -Fc "$protected_path" "$AUTH_LOG" || true)"
expect 403 IPS-LAB-QUARANTINED -X GET "$BASE/ips-lab/protected?client=lab-client"
after_block="$(grep -Fc "$protected_path" "$AUTH_LOG" || true)"
[[ "$before_block" == "$after_block" ]] || { echo "quarantined request unexpectedly reached AUTH" >&2; exit 1; }
echo "IPS cooperative IDS/IPS mitigation passed"
