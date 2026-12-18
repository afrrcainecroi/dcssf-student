#!/usr/bin/env bash
set -euo pipefail
IMAGE="${DCSSF_IMAGE:-francoarcieri/dcssf:07.05}"
command -v docker >/dev/null 2>&1 || { echo "Docker CLI non trovato." >&2; exit 2; }
docker pull "$IMAGE"
docker image inspect "$IMAGE" >/dev/null
echo "IMMAGINE_PRONTA $IMAGE"
