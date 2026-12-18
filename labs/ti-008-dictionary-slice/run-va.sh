#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
CONTAINER_ID="${DCSSF_CONTAINER_ID:-38d7ae42cc9b}"

command -v docker >/dev/null 2>&1 || { echo "docker CLI unavailable" >&2; exit 2; }
actual_id="$(docker inspect --format '{{.Id}}' "$CONTAINER_ID")"
[[ "$actual_id" == "$CONTAINER_ID"* ]] || { echo "Container ID mismatch." >&2; exit 2; }
state="$(docker inspect --format '{{.State.Status}}' "$actual_id")"
[[ "$state" == running ]] || { echo "Authorized container is not running (state=$state)." >&2; exit 2; }
image="$(docker inspect --format '{{.Config.Image}}' "$actual_id")"
mounts="$(docker inspect --format '{{range .Mounts}}{{printf "%s|%s\n" .Source .Destination}}{{end}}' "$actual_id")"

# Find a bind mount whose host source contains this exact fixture.
LAB_PATH=""
while IFS='|' read -r source destination; do
  [[ -n "$source" && -n "$destination" ]] || continue
  source="$(realpath -m "$source")"
  case "$SCRIPT_DIR/" in
    "$source"/*)
      relative="${SCRIPT_DIR#"$source"}"
      LAB_PATH="$destination$relative"
      break
      ;;
  esac
done <<< "$mounts"
[[ -n "$LAB_PATH" ]] || {
  echo "Fixture path is not inside a bind mount of the authorized container." >&2
  exit 2
}

echo "AUTHORIZED_CONTAINER=$actual_id"
echo "IMAGE=$image"
echo "FIXTURE_MOUNT=$SCRIPT_DIR -> $LAB_PATH"
docker exec "$actual_id" sh -ec "
  test -x /va
  test -r '$LAB_PATH/ti008.conf'
  test -r '$LAB_PATH/ti008.ars'
  test -r '$LAB_PATH/ti008.scm'
  test -w '$LAB_PATH/run/reports'
  echo VA_SHA256=\$(sha256sum /va | awk '{print \$1}')
  if ps -eo comm= | grep -Fxq va; then
    echo 'Existing /va process found; refusing to start another.' >&2
    exit 3
  fi
"

echo "Starting /va in the authorized container. Stop only this foreground exec with Ctrl-C."
exec docker exec -it -w "$LAB_PATH" "$actual_id" /va ti008.conf
