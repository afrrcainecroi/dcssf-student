#!/usr/bin/env bash
set -euo pipefail
NAME="dcssf-training-first-page"
if ! docker container inspect "$NAME" >/dev/null 2>&1; then echo "DCSSF non è in esecuzione."; exit 0; fi
owner="$(docker container inspect --format '{{ index .Config.Labels "dcssf.training" }}' "$NAME")"
[[ "$owner" == "first-page" ]] || { echo "Il container $NAME non appartiene a questo laboratorio; lasciato intatto." >&2; exit 2; }
docker stop --time 5 "$NAME" >/dev/null
echo "DCSSF fermato."
