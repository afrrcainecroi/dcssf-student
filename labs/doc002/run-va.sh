#!/usr/bin/env bash
set -euo pipefail
_TEST_SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
_TEST_ROOT="$_TEST_SCRIPT_DIR"
while [[ ! -f "$_TEST_ROOT/scripts/python-env.sh" && "$_TEST_ROOT" != / ]]; do _TEST_ROOT="$(dirname "$_TEST_ROOT")"; done
source "$_TEST_ROOT/scripts/python-env.sh"
unset _TEST_SCRIPT_DIR _TEST_ROOT
scenario=${1:?usage: run-va.sh cybersecurity|health|supplychain|finance}
root=$(cd "$(dirname "$0")" && pwd)
case "$scenario" in cybersecurity|health|supplychain|finance) ;; *) echo "scenario non valido" >&2; exit 2;; esac
image="${DCSSF_IMAGE:-francoarcieri/dcssf:07.05}"
name="dcssf-doc002-$scenario"
guile_load_path="${DCSSF_GUILE_LOAD_PATH:-/new_devs/usr/local/mtfa-guile-libs/share/guile/site/3.0/}"
guile_compiled_path="${DCSSF_GUILE_LOAD_COMPILED_PATH:-/new_devs/usr/local/mtfa-guile-libs/}"
ld_library_path="${DCSSF_LD_LIBRARY_PATH:-/new_devs/usr/local/mtfa-guile-libs/lib/:/new_devs/usr/local/shared/lib/}"
command -v docker >/dev/null 2>&1 || { echo "docker CLI required" >&2; exit 2; }
[[ "$(uname -s)" == Linux ]] || { echo "DOC-002 requires Linux Docker host networking" >&2; exit 2; }
"$PYTHON" "$root/tools/prepare_config.py" "$scenario"
conf="$root/$scenario/lab.conf"
[[ -f "$conf" && -f "$root/$scenario/lab.ars" && -f "$root/$scenario/lab.scm" ]] || { echo "generated lab.conf or authored lab.ars missing" >&2; exit 2; }
docker image inspect "$image" >/dev/null
docker container inspect "$name" >/dev/null 2>&1 && { echo "container $name exists; stop it first" >&2; exit 1; }
"$PYTHON" - "$scenario" "$root/tools/profiles.json" <<'PY'
import json,socket,sys
p=json.load(open(sys.argv[2]))[sys.argv[1]]
ports=[p['va_port'],p['va_port']+1,p['control_base'],p['control_base']+5,p['control_base']+6,p['control_base']+7,p['control_base']+8]
for port in ports:
 s=socket.socket();s.settimeout(.15)
 try:
  if s.connect_ex(('127.0.0.1',port))==0: raise SystemExit(f'VA/control port {port} already occupied')
 finally:s.close()
for service in p['services']:
 try:s=socket.create_connection(('127.0.0.1',service['port']),.5);s.close()
 except OSError as e:raise SystemExit(f"backend {service['role']} unavailable on {service['port']}: {e}")
PY
pref='test -x /va && test -r /lab/'"$scenario"'/lab.conf && test -r /lab/'"$scenario"'/lab.ars && test -r /lab/'"$scenario"'/lab.scm && test -d "${GUILE_LOAD_PATH%/}" && test -r "${GUILE_LOAD_COMPILED_PATH%/}/mtfa/eis.go" && test -r "${GUILE_LOAD_COMPILED_PATH%/}/mtfa/va.go"'
docker run --rm --entrypoint /bin/sh \
  --mount "type=bind,src=$root,dst=/lab,readonly" \
  --env "GUILE_LOAD_PATH=$guile_load_path" \
  --env "GUILE_LOAD_COMPILED_PATH=$guile_compiled_path" \
  --env "LD_LIBRARY_PATH=$ld_library_path" "$image" -ec "$pref"
cleanup(){ docker stop --time 5 "$name" >/dev/null 2>&1 || true; }
trap cleanup EXIT INT TERM
exec_docker() {
 docker run --rm --name "$name" --net host \
    --mount "type=bind,src=$root,dst=/lab,readonly" \
   --mount "type=bind,src=$root/$scenario/run/reports,dst=/lab/$scenario/run/reports" \
   --workdir "/lab/$scenario" \
   --env "GUILE_LOAD_PATH=$guile_load_path" \
   --env "GUILE_LOAD_COMPILED_PATH=$guile_compiled_path" \
   --env "LD_LIBRARY_PATH=$ld_library_path" \
   --entrypoint /va "$image" lab.conf
}
exec_docker
