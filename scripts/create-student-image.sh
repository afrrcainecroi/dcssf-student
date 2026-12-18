#!/usr/bin/env bash
# Conservative filesystem compaction. Run this on Franco's Docker host.
set -Eeuo pipefail

SOURCE_IMAGE="${DCSSF_SOURCE_IMAGE:-francoarcieri/dcssf:07.05}"
TARGET_IMAGE="${DCSSF_TARGET_IMAGE:-francoarcieri/dcssf:07.05-slim}"
MODE=apply
case "${1:-}" in
  --dry-run) MODE=dry-run ;;
  "") ;;
  *) echo "Usage: $0 [--dry-run]" >&2; exit 2 ;;
esac

for tool in docker jq python3; do
  command -v "$tool" >/dev/null || { echo "Missing required host tool: $tool" >&2; exit 2; }
done
docker image inspect "$SOURCE_IMAGE" >/dev/null 2>&1 || { echo "Source image not found: $SOURCE_IMAGE" >&2; exit 2; }
if [[ "$SOURCE_IMAGE" == "$TARGET_IMAGE" ]]; then echo "Source and target tags must differ." >&2; exit 2; fi
if docker image inspect "$TARGET_IMAGE" >/dev/null 2>&1; then
  echo "Target tag already exists; refusing to overwrite: $TARGET_IMAGE" >&2; exit 2
fi

STAMP="$(date -u +%Y%m%dT%H%M%SZ)-$$"
NAME="dcssf-slim-build-$STAMP"
WORK="${TMPDIR:-/tmp}/$NAME"
mkdir -m 700 "$WORK"
CREATED=0
cleanup() {
  if (( CREATED )); then docker rm -f "$NAME" >/dev/null 2>&1 || true; fi
}
trap cleanup EXIT INT TERM

docker image inspect "$SOURCE_IMAGE" >"$WORK/image-inspect.json"
# docker export/import discards image metadata and volumes. Refuse cases we cannot
# safely recreate, rather than silently publishing a behaviorally different image.
jq -e '.[0].Config.Volumes == null or (.[0].Config.Volumes | length == 0)' "$WORK/image-inspect.json" >/dev/null || {
  echo "BLOCKER: source declares VOLUME paths; export/import cannot preserve volume metadata." >&2; exit 3;
}
jq -e '.[0].Config.OnBuild == null or (.[0].Config.OnBuild | length == 0)' "$WORK/image-inspect.json" >/dev/null || {
  echo "BLOCKER: source has ONBUILD triggers that docker import cannot restore." >&2; exit 3;
}
jq -e '.[0].Config.Shell == null or (.[0].Config.Shell | length == 0)' "$WORK/image-inspect.json" >/dev/null || {
  echo "BLOCKER: source declares a non-default SHELL; docker import --change cannot restore SHELL." >&2; exit 3;
}
if jq -r '.[0].Config.Env[]? | split("=")[0]' "$WORK/image-inspect.json" | grep -Eiq '(PASS(word)?|TOKEN|SECRET|CREDENTIAL|PRIVATE.?KEY)'; then
  echo "BLOCKER: image ENV contains a secret-like variable name. Review the source configuration locally before copying it into a distributable image." >&2
  exit 3
fi

echo "Source image: $SOURCE_IMAGE"
echo "Target image: $TARGET_IMAGE"
echo "Container name: $NAME (uniquely generated; cleanup is restricted to this name)"
echo "Original operational config (ENV values omitted; preserved from private inspect file):"
jq '.[0] | {Id, RepoTags, Os, Architecture, Config: (.Config | {Env: ((.Env // []) | map(split("=")[0])),Path,WorkingDir,Entrypoint,Cmd,User,Labels,ExposedPorts,Volumes,StopSignal,Healthcheck,Shell})}' "$WORK/image-inspect.json"

echo "Initial runtime inventory (collected from temporary source container):"
# Override the image entrypoint/command for the inspection container so an
# application or NVIDIA wrapper is never started during image preparation.
docker create --name "$NAME" --user 0:0 --entrypoint /bin/sh "$SOURCE_IMAGE" -c 'sleep 600' >/dev/null
CREATED=1
docker inspect "$NAME" >"$WORK/container-inspect.json"
docker start "$NAME" >/dev/null
docker exec "$NAME" sh -c 'printf "== identity ==\\n"; id; printf "== commands ==\\n"; command -v guile || true; command -v /va || true; printf "== runtime roots ==\\n"; du -sh /usr/local/cuda-12.1 /usr/local/zed /usr/local/lib /usr/lib /root/.cache /opt/nvidia/nsight-compute 2>/dev/null || true; printf "== GPU entrypoint/config hints ==\\n"; env | grep -E "^(NVIDIA|CUDA|LD_LIBRARY_PATH|GUILE_LOAD_PATH|GUILE_LOAD_COMPILED_PATH)=" || true; printf "== mounts ==\\n"; cat /proc/mounts | head -40; printf "== selected file inventory ==\\n"; find /usr/local/cuda-12.1 /usr/local/zed /usr/local/lib /opt/nvidia/nsight-compute -maxdepth 2 -type f -print 2>/dev/null | head -250' | tee "$WORK/runtime-inventory.txt"
docker stop "$NAME" >/dev/null

echo "Planned exact removals:"
for path in /opt/nvidia/nsight-compute /root/.cache; do
  if docker start "$NAME" >/dev/null 2>&1; then
    docker exec "$NAME" sh -c 'test ! -e "$1" || du -sh "$1"' sh "$path" || true
    docker stop "$NAME" >/dev/null
  fi
  printf '  %s (if present): Nsight Compute developer/profiling tools or disposable user cache\n' "$path"
done
echo "No CUDA runtime/compiler tree, ZED tree, /usr/lib, /usr/local/lib, Guile/MTFA files, headers, or static libraries are removed by this version."
if [[ "$MODE" == dry-run ]]; then
  echo "Dry run complete. No filesystem changes or target image were made. Inventory: $WORK/runtime-inventory.txt"
  # The explicitly created stopped container is removed by EXIT trap.
  exit 0
fi

docker start "$NAME" >/dev/null
docker exec "$NAME" sh -eu -c 'rm -rf -- /opt/nvidia/nsight-compute /root/.cache'
docker stop "$NAME" >/dev/null

# Restore Docker config through docker import --change. NVIDIA's injected
# entrypoint is removed when it is clearly an NVIDIA runtime wrapper; Docker
# still permits --gpus all on compatible hosts via the host runtime.
python3 - "$WORK/image-inspect.json" "$WORK/changes.json" <<'PY'
import json, sys
image=json.load(open(sys.argv[1]))[0]
c=image.get("Config") or {}
changes=[]
for item in c.get("Env") or []: changes.append("ENV " + item)
for key in (c.get("Labels") or {}): changes.append("LABEL " + key + "=" + json.dumps(c["Labels"][key], ensure_ascii=False))
for port in (c.get("ExposedPorts") or {}): changes.append("EXPOSE " + port)
if c.get("User"): changes.append("USER " + c["User"])
if c.get("WorkingDir"): changes.append("WORKDIR " + c["WorkingDir"])
ep=c.get("Entrypoint")
if ep and not any("nvidia" in str(x).lower() and ("entrypoint" in str(x).lower() or "container" in str(x).lower()) for x in ep):
    # JSON array form preserves argument boundaries.
    changes.append("ENTRYPOINT " + json.dumps(ep, ensure_ascii=False))
elif ep:
    print("Notice: NVIDIA entrypoint wrapper removed; original CMD retained.", file=sys.stderr)
cmd=c.get("Cmd")
if cmd: changes.append("CMD " + json.dumps(cmd, ensure_ascii=False))
if c.get("StopSignal"): changes.append("STOPSIGNAL " + c["StopSignal"])
if c.get("Healthcheck"):
    h=c["Healthcheck"]
    test=h.get("Test") or []
    if test == ["NONE"]:
        changes.append("HEALTHCHECK NONE")
    elif test:
        options=[]
        for key, option in (("Interval","interval"),("Timeout","timeout"),("StartPeriod","start-period"),("StartInterval","start-interval")):
            if h.get(key): options.append("--"+option+"="+format(h[key]/1e9,"g")+"s")
        if h.get("Retries"): options.append("--retries="+str(h["Retries"]))
        if test[0] == "CMD":
            command="CMD "+json.dumps(test, ensure_ascii=False)
        elif test[0] == "CMD-SHELL":
            command="CMD "+(test[1] if len(test)>1 else "")
        else:
            raise SystemExit("Unsupported healthcheck form; refusing metadata loss: "+repr(test[0]))
        changes.append("HEALTHCHECK " + " ".join(options+[command]))
json.dump(changes,open(sys.argv[2],"w"))
PY

docker export "$NAME" >"$WORK/rootfs.tar"
python3 - "$WORK/changes.json" "$WORK/rootfs.tar" "$TARGET_IMAGE" <<'PY'
import json, subprocess, sys
changes=json.load(open(sys.argv[1]))
image=json.load(open(sys.argv[1].replace("changes.json","image-inspect.json")))[0]
cmd=["docker","import"]
platform="/".join(x for x in (image.get("Os"), image.get("Architecture"), image.get("Variant")) if x)
if platform: cmd += ["--platform", platform]
for change in changes: cmd += ["--change", change]
cmd += [sys.argv[2], sys.argv[3]]
subprocess.run(cmd, check=True)
PY
rm -f "$WORK/rootfs.tar"

echo "Imported image details:"
docker image inspect "$TARGET_IMAGE" --format 'id={{.Id}} size_bytes={{.Size}} os={{.Os}} arch={{.Architecture}} entrypoint={{json .Config.Entrypoint}} cmd={{json .Config.Cmd}} user={{.Config.User}} workdir={{.Config.WorkingDir}}'
echo "Run the separate verification script before distributing."
echo "Rollback: docker image rm '$TARGET_IMAGE' (only if you choose to discard this result)."
echo "Temporary container removed automatically; private work files retained at $WORK for audit. Remove that exact directory when no longer needed."
