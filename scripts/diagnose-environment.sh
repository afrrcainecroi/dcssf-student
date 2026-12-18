#!/usr/bin/env bash
# Read-only environment collection. Save/redirect stdout to create a shareable log.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
section() { printf '\n===== %s =====\n' "$1"; }
run() { printf '$'; printf ' %q' "$@"; printf '\n'; "$@" 2>&1 || printf '[exit %s]\n' "$?"; }
hash_file() { if [[ -f "$1" ]]; then sha256sum "$1"; else printf 'MISSING %s\n' "$1"; fi; }

section identity
printf 'timestamp_utc=%s\nroot=%s\nuser=%s uid=%s gid=%s groups=%s\n' \
  "$(date -u +%FT%TZ)" "$ROOT" "$(id -un)" "$(id -u)" "$(id -g)" "$(id -G)"
run uname -a
run uname -m
[[ ! -r /etc/os-release ]] || sed -n '1,12p' /etc/os-release
run getconf LONG_BIT
run date '+local=%F %T %Z %z'
run date -u '+utc=%F %T UTC'
run docker version --format 'client={{.Client.Version}} server={{.Server.Version}}' 2>/dev/null || true

section files_and_hashes
for f in "$ROOT/waf/internal.ars" "$ROOT/waf/internal.conf" "$ROOT/waf/internal.scm" "$ROOT/waf/baseline/cyber.ars" "$ROOT/waf/baseline/cyber.conf" "$ROOT/waf/baseline/cyber.scm"; do hash_file "$f"; done
printf '%s\n' 'binary hash (inside running lab container):'
docker exec dcssf-waf-internal-lab sh -c 'sha256sum /va; ldd /va 2>&1' 2>&1 || true
printf '%s\n' 'script hashes:'
find "$ROOT/scripts" -maxdepth 1 -type f -print0 | sort -z | xargs -0 sha256sum 2>&1
printf '%s\n' 'mode/type/link inventory (ZIP extraction evidence):'
find "$ROOT/scripts" "$ROOT/waf" "$ROOT/logs" -maxdepth 2 -printf '%M %u:%g %y %p%l\n' 2>&1 | sort | head -300

section docker_image_and_mounts
docker inspect dcssf-waf-internal-lab --format 'container={{.Id}} image_ref={{.Config.Image}} image_id={{.Image}} user={{.Config.User}} workdir={{.Config.WorkingDir}} mounts={{json .Mounts}}' 2>&1 || true
docker inspect dcssf-waf-internal-lab --format 'state={{json .State}} restart_count={{.RestartCount}} started={{.State.StartedAt}} finished={{.State.FinishedAt}} oom_killed={{.State.OOMKilled}} exit_code={{.State.ExitCode}}' 2>&1 || true
docker events --since 24h --filter container=dcssf-waf-internal-lab --format '{{.Time}} {{.Action}} name={{index .Actor.Attributes "name"}} image={{index .Actor.Attributes "image"}}' 2>&1 || true
image="${DCSSF_IMAGE:-francoarcieri/dcssf:07.05}"
docker image inspect "$image" --format 'reference={{.RepoTags}} image_id={{.Id}} digests={{json .RepoDigests}} os={{.Os}} arch={{.Architecture}}' 2>&1 || true
printf '%s\n' 'container environment values intentionally omitted (may contain secrets).'

section ports_backends
python3 - <<'PY'
import socket
for host, port in [('127.0.0.1',32456),('127.0.0.1',5000),('127.0.0.1',5001)]:
    s=socket.socket(); s.settimeout(.5)
    try: s.connect((host,port)); print(f'{host}:{port}=OPEN')
    except Exception as e: print(f'{host}:{port}=CLOSED ({e})')
    finally: s.close()
PY

section permissions_reports_and_residual_state
for p in "$ROOT" "$ROOT/waf" "$ROOT/waf/internal-report" "$ROOT/logs" "$ROOT/logs/auth.log" "$ROOT/logs/app.log" "$ROOT/logs/servers.pids"; do
  [[ ! -e "$p" && ! -L "$p" ]] || stat -c '%A mode=%a owner=%u:%g type=%F path=%n' "$p" 2>&1
done
find "$ROOT/waf/internal-report" -maxdepth 1 -type f -printf '%M %u:%g %f size=%s mtime=%TY-%Tm-%TdT%TH:%TM:%TS\n' 2>&1 | sort
if [[ -e "$ROOT/waf/core.1" ]]; then
  stat -c 'CORE candidate: %A mode=%a owner=%u:%g size=%s mtime=%y ctime=%z path=%n' "$ROOT/waf/core.1" 2>&1
  file "$ROOT/waf/core.1" 2>&1 || true
  sha256sum "$ROOT/waf/core.1" 2>&1 || true
else
  printf 'No waf/core.1 present at collection time.\n'
fi
printf 'host core_pattern='; cat /proc/sys/kernel/core_pattern 2>/dev/null || echo unavailable
printf 'pidfile contents (not signaled):\n'; [[ ! -f "$ROOT/logs/servers.pids" ]] || sed -n '1,10p' "$ROOT/logs/servers.pids"

section host_dependencies
for cmd in bash curl python3 docker sha256sum stat find awk; do command -v "$cmd" || true; done
python3 --version 2>&1 || true
if command -v dpkg-query >/dev/null 2>&1; then dpkg-query -W -f='${binary:Package} ${Version}\n' docker.io docker-ce docker-compose-plugin curl python3 2>/dev/null || true; fi
if command -v pacman >/dev/null 2>&1; then pacman -Q docker curl python 2>/dev/null || true; fi
printf 'C++ compiler (only required for timeset-unit/benchmark): '; command -v "${CXX:-g++}" || true

section timing_harness
printf 'wait_multiplier=%s (valid values 1,2,5,10)\n' "${DCSSF_TEST_WAIT_MULTIPLIER:-1}"
rg -n 'sleep |wait_for_report|ensure_no_report_for|--max-time|time.sleep|timeout' "$ROOT/scripts" 2>&1 || true
printf '%s\n' 'Diagnostic rerun examples (preserve oracles):'
printf 'DCSSF_TEST_DEBUG=1 DCSSF_TEST_WAIT_MULTIPLIER=1 ./scripts/run-tests.sh --group ids-logic\n'
printf 'DCSSF_TEST_DEBUG=1 DCSSF_TEST_WAIT_MULTIPLIER=5 ./scripts/run-tests.sh --group ids-logic\n'
printf 'Repeat http-parity independently at multiplier 1 and 5; do not infer identical causes.\n'
printf 'Container environment values are deliberately not collected; inspect secrets locally only if required.\n'
printf '\nCollection is read-only: no services started/stopped, files removed, or reports changed.\n'
