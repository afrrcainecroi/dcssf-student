#!/usr/bin/env bash
set -euo pipefail
NAME="dcssf-guided-011a-va"
if ! command -v docker >/dev/null 2>&1; then echo "docker CLI not found" >&2; exit 2; fi
if docker container inspect "$NAME" >/dev/null 2>&1; then
  LABEL="$(docker container inspect --format '{{ index .Config.Labels "dcssf.guided-lab" }}' "$NAME")"
  if [[ "$LABEL" != doc-011a ]]; then echo "Refusing to stop $NAME: it is not labeled for DOC-011A." >&2; exit 1; fi
  docker stop --time 5 "$NAME" >/dev/null
  echo "Stopped $NAME."
else
  echo "No running $NAME container."
fi
