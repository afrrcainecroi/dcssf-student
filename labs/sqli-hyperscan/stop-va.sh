#!/usr/bin/env bash
set -euo pipefail
NAME=dcssf-lab-sqli-hyperscan
if ! command -v docker >/dev/null 2>&1; then echo "Docker CLI non trovato." >&2; exit 2; fi
if ! docker container inspect "$NAME" >/dev/null 2>&1; then echo "DCSSF_NOT_RUNNING"; exit 0; fi
OWNER="$(docker container inspect --format '{{ index .Config.Labels "dcssf.training" }}' "$NAME" 2>/dev/null || true)"
if [[ "$OWNER" != "sqli-hyperscan" ]]; then echo "Container $NAME non appartiene al laboratorio; non arrestato." >&2; exit 2; fi
docker stop --time 5 "$NAME" >/dev/null
echo "DCSSF_STOPPED"
