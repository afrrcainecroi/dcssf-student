#!/usr/bin/env bash
set -euo pipefail
IMAGE="${DCSSF_IMAGE:-francoarcieri/dcssf:07.05}"
command -v docker >/dev/null 2>&1 || { echo "Docker CLI non trovato." >&2; exit 2; }
docker version >/dev/null || { echo "Daemon Docker non disponibile." >&2; exit 2; }
if docker image inspect "$IMAGE" >/dev/null 2>&1; then
  echo "IMMAGINE_DISPONIBILE $IMAGE"
else
  echo "IMMAGINE_ASSENTE $IMAGE"
  echo "Usa scripts/pull-runtime-image.sh se il registry è raggiungibile, oppure scripts/load-runtime-image.sh ARCHIVIO.tar."
  exit 1
fi
