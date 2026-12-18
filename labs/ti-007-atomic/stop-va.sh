#!/usr/bin/env bash
set -euo pipefail
NAME="dcssf-ti-007-atomic-va"
if ! command -v docker >/dev/null 2>&1; then echo "docker CLI unavailable" >&2; exit 2; fi
if docker container inspect "$NAME" >/dev/null 2>&1; then
  label="$(docker container inspect --format '{{ index .Config.Labels "dcssf.ti-007-atomic.lab" }}' "$NAME")"
  [[ "$label" == true ]] || { echo "Refusing to stop unrelated container $NAME." >&2; exit 1; }
  docker stop --time 5 "$NAME" >/dev/null
  echo "Stopped $NAME."
else
  echo "No atomic-lab VA container."
fi
