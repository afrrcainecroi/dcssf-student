#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$ROOT/scripts/report-wait.sh"
BASE="${DCSSF_BASE_URL:-http://127.0.0.1:32456}"
REPORT="$ROOT/waf/internal-report/http_parity"
AUTH_LOG="$ROOT/logs/auth.log"
mkdir -p "$ROOT/logs"
mkdir -p "$(dirname "$REPORT")"
[[ -f "$AUTH_LOG" ]] || touch "$AUTH_LOG"

request() {
  curl --noproxy '*' -sS --max-time 8 -o "${TMPDIR:-/tmp}/dcssf-http-parity.body" \
    -w '%{http_code}' "$@"
}
assert_response() {
  local expected_status="$1" expected_body="$2" actual_status
  shift 2
  actual_status="$(request "$@")"
  [[ "$actual_status" == "$expected_status" ]] || {
    echo "HTTP parity expected status $expected_status, got $actual_status" >&2; exit 1;
  }
  grep -Fq "$expected_body" "${TMPDIR:-/tmp}/dcssf-http-parity.body" || {
    echo "HTTP parity response body missing '$expected_body'" >&2; exit 1;
  }
}

assert_response 200 HTTP-PARITY-PAIR \
  --data 'same=body&body_only=present&empty=' \
  "$BASE/http-parity/pair?same=query"
assert_response 200 HTTP-PARITY-EMPTY-PRESENT \
  --data 'empty=' "$BASE/http-parity/empty"
assert_response 200 HTTP-PARITY-JSON \
  -H 'Content-Type: application/json' --data-binary '{"same":"body-json","raw":"kept"}' \
  "$BASE/http-parity/json"

# A missing body key must fall through to the configured backend route; it may
# not be treated as an empty value or as a present form field. AUTH's POST
# fallback deliberately returns HTTP 404 with body NOT_FOUND (AUTH_NOT_FOUND
# is the distinct GET fallback response).
missing_path='AUTH|REQ|anonymous|POST|/http-parity/missing|TX-ANONYMOUS-001'
missing_before="$(grep -Fc "$missing_path" "$AUTH_LOG" || true)"
missing_status="$(request --data-binary '' "$BASE/http-parity/missing")"
[[ "$missing_status" == 404 ]] || {
  echo "missing HTTP.DATA key expected backend 404, got $missing_status" >&2; exit 1;
}
grep -Fq 'NOT_FOUND' "${TMPDIR:-/tmp}/dcssf-http-parity.body" || {
  echo "missing-key request did not reach expected backend fallback" >&2; exit 1;
}
missing_after="$(grep -Fc "$missing_path" "$AUTH_LOG" || true)"
[[ "$missing_after" -eq "$((missing_before + 1))" ]] || {
  echo "missing-key request was not recorded exactly once by the AUTH backend" >&2; exit 1;
}

# Send headers and a body in separate writes. The IPS must wait until the full
# content-length has arrived before evaluating its HTTP.DATA predicate.
blocked_before="$(grep -c 'POST|/http-parity/blocked|' "$AUTH_LOG" || true)"
python3 - "$BASE" <<'PY'
import socket, sys, time
from urllib.parse import urlsplit
url = urlsplit(sys.argv[1])
host = url.hostname or "127.0.0.1"
port = url.port or 80
sock = socket.create_connection((host, port), timeout=5)
sock.settimeout(5)
sock.sendall(b"POST /http-parity/blocked HTTP/1.1\r\nHost: localhost\r\nContent-Type: application/x-www-form-urlencoded\r\nContent-Length: 8\r\nConnection: close\r\n\r\nden")
time.sleep(0.15)
sock.sendall(b"y=yes")
response = bytearray()
while True:
    chunk = sock.recv(4096)
    if not chunk:
        break
    response.extend(chunk)
sock.close()
if b" 403 " not in response.split(b"\r\n", 1)[0] or b"HTTP-PARITY-BLOCKED" not in response:
    sys.stderr.write("fragmented body request did not receive expected local 403\n")
    sys.stderr.write(response.decode("latin1", "replace"))
    raise SystemExit(1)
PY
blocked_after="$(grep -c 'POST|/http-parity/blocked|' "$AUTH_LOG" || true)"
[[ "$blocked_before" == "$blocked_after" ]] || {
  echo "blocked request unexpectedly reached AUTH backend" >&2; exit 1;
}

rm -f "$REPORT"
observe_path='AUTH|REQ|anonymous|POST|/http-parity/observe|TX-ANONYMOUS-001'
observe_before="$(grep -Fc "$observe_path" "$AUTH_LOG" || true)"
request --data 'same=body' "$BASE/http-parity/observe?same=query" >/dev/null
observe_after="$(grep -Fc "$observe_path" "$AUTH_LOG" || true)"
[[ "$observe_after" -eq "$((observe_before + 1))" ]] || {
  echo "HTTP parity Observation request did not reach the AUTH backend" >&2; exit 1;
}
if ! wait_for_report "$REPORT" 3000 nonempty; then
  echo "HTTP parity request reached AUTH, but IDS did not emit its report" >&2; exit 1;
fi
grep -Fq 'query=query body=body' "$REPORT" || {
  echo "IDS HTTP parity report has incorrect or missing query/body values" >&2; exit 1;
}
echo "HTTP observable parity cases passed"
