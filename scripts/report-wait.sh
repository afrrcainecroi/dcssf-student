#!/usr/bin/env bash
# Shared bounded report waits for the DCSSF test harness.
# Usage: wait_for_report PATH [TIMEOUT_MS] [exists|nonempty]
#        ensure_no_report_for PATH [WINDOW_MS] [exists|nonempty]
REPORT_WAITED_MS=0
REPORT_POLL_COUNT=0
REPORT_SEEN_AT_MS=
DCSSF_WAIT_MULTIPLIER="${DCSSF_TEST_WAIT_MULTIPLIER:-1}"
[[ "$DCSSF_WAIT_MULTIPLIER" =~ ^(1|2|5|10)$ ]] || {
  echo "report-wait: DCSSF_TEST_WAIT_MULTIPLIER must be 1, 2, 5, or 10" >&2; return 2 2>/dev/null || exit 2;
}
scale_wait_ms() { printf '%s' "$(( $1 * DCSSF_WAIT_MULTIPLIER ))"; }
scale_sleep_seconds() { awk -v seconds="$1" -v multiplier="$DCSSF_WAIT_MULTIPLIER" 'BEGIN { printf "%.2f", seconds * multiplier }'; }

_report_present() {
  local path="$1" mode="${2:-nonempty}"
  case "$mode" in
    exists) [[ -e "$path" ]] ;;
    nonempty) [[ -s "$path" ]] ;;
    *) echo "report-wait: unknown presence mode: $mode" >&2; return 2 ;;
  esac
}

_report_debug() {
  [[ "${DCSSF_TEST_DEBUG:-0}" == 1 ]] || return 0
  if [[ -n "$REPORT_SEEN_AT_MS" ]]; then
    printf 'DEBUG report-wait: path=%s waited_ms=%s poll_count=%s report_seen_at_ms=%s result=%s\n' \
      "$1" "$REPORT_WAITED_MS" "$REPORT_POLL_COUNT" "$REPORT_SEEN_AT_MS" "$2" >&2
  else
    printf 'DEBUG report-wait: path=%s waited_ms=%s poll_count=%s result=%s\n' \
      "$1" "$REPORT_WAITED_MS" "$REPORT_POLL_COUNT" "$2" >&2
  fi
}

wait_for_report() {
  local path="$1" timeout_ms="$(scale_wait_ms "${2:-1000}")" mode="${3:-nonempty}"
  local poll_interval_ms=50
  [[ "$timeout_ms" =~ ^[0-9]+$ ]] || { echo "report-wait: invalid timeout: $timeout_ms" >&2; return 2; }
  [[ "$mode" == exists || "$mode" == nonempty ]] || { echo "report-wait: unknown presence mode: $mode" >&2; return 2; }
  REPORT_WAITED_MS=0
  REPORT_POLL_COUNT=0
  REPORT_SEEN_AT_MS=
  while :; do
    REPORT_POLL_COUNT=$((REPORT_POLL_COUNT + 1))
    if _report_present "$path" "$mode"; then
      REPORT_SEEN_AT_MS="$REPORT_WAITED_MS"
      _report_debug "$path" PRESENT
      return 0
    fi
    if (( REPORT_WAITED_MS >= timeout_ms )); then
      _report_debug "$path" TIMEOUT
      return 1
    fi
    sleep 0.05 || return $?
    REPORT_WAITED_MS=$((REPORT_WAITED_MS + poll_interval_ms))
  done
}

# Returns success only if the report remains absent for the entire window.
ensure_no_report_for() {
  local path="$1" window_ms="$(scale_wait_ms "${2:-500}")" mode="${3:-exists}"
  local poll_interval_ms=50
  [[ "$window_ms" =~ ^[0-9]+$ ]] || { echo "report-wait: invalid window: $window_ms" >&2; return 2; }
  [[ "$mode" == exists || "$mode" == nonempty ]] || { echo "report-wait: unknown presence mode: $mode" >&2; return 2; }
  REPORT_WAITED_MS=0
  REPORT_POLL_COUNT=0
  REPORT_SEEN_AT_MS=
  while :; do
    REPORT_POLL_COUNT=$((REPORT_POLL_COUNT + 1))
    if _report_present "$path" "$mode"; then
      REPORT_SEEN_AT_MS="$REPORT_WAITED_MS"
      _report_debug "$path" UNEXPECTEDLY_PRESENT
      return 1
    fi
    if (( REPORT_WAITED_MS >= window_ms )); then
      _report_debug "$path" ABSENT_FOR_WINDOW
      return 0
    fi
    sleep 0.05 || return $?
    REPORT_WAITED_MS=$((REPORT_WAITED_MS + poll_interval_ms))
  done
}
