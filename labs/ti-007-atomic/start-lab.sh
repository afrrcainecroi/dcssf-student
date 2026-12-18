#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_STARTED=0
cleanup() {
  if (( BACKEND_STARTED )); then bash "$ROOT/stop-backends.sh" || true; fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
bash "$ROOT/start-backends.sh"
BACKEND_STARTED=1
bash "$ROOT/run-va.sh"
