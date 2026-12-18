#!/usr/bin/env bash
set -euo pipefail
IMAGE="${DCSSF_IMAGE:-francoarcieri/dcssf:07.05}"
archive="${1:-}"
[[ -n "$archive" && -f "$archive" ]] || { echo "Uso: scripts/load-runtime-image.sh ARCHIVIO_DOCKER.tar" >&2; exit 2; }
command -v docker >/dev/null 2>&1 || { echo "Docker CLI non trovato." >&2; exit 2; }
docker load --input "$archive"
docker image inspect "$IMAGE" >/dev/null || { echo "L'archivio non contiene $IMAGE. Impostare DCSSF_IMAGE se il tag locale è diverso." >&2; exit 1; }
echo "IMMAGINE_PRONTA $IMAGE"
