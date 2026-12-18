#!/usr/bin/env python3
"""Operator qualification of HS-01/02/03 using one already-authorized VA container."""
import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import shlex
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
IMAGE = "francoarcieri/dcssf:07.05"
HOST_PORTS = (32680, 32681, 32682, 32685, 32686, 32687, 32688, 32880)
WORKDIR = "/dcssf-test/labs/sqli-hyperscan"
ENV = {
    "GUILE_AUTO_COMPILE": "0",
    "GUILE_LOAD_PATH": "/new_devs/usr/local/mtfa-guile-libs/share/guile/site/3.0/",
    "GUILE_LOAD_COMPILED_PATH": "/new_devs/usr/local/mtfa-guile-libs/",
    "LD_LIBRARY_PATH": "/new_devs/usr/local/mtfa-guile-libs/lib/:/new_devs/usr/local/shared/lib/",
}


def command(args, check=True):
    return subprocess.run(args, text=True, capture_output=True, check=check, timeout=15)


def docker_exec(container, *args, check=True):
    return command(["docker", "exec", container, *args], check=check)


def inspect_container(container):
    fmt = "{{.Id}}|{{.State.Status}}|{{.Config.Image}}|{{.HostConfig.NetworkMode}}"
    result = command(["docker", "inspect", "--format", fmt, container])
    full_id, state, image, network = result.stdout.strip().split("|", 3)
    if not full_id.startswith(container) or state != "running" or image != IMAGE:
        raise RuntimeError(f"container authorization check failed: {result.stdout.strip()}")
    if network != "host":
        raise RuntimeError(f"expected host networking for the loopback teaching fixture, got {network}")
    return {"id": full_id, "state": state, "image": image, "network": network}


def existing_va_pids(container):
    result = docker_exec(container, "sh", "-lc", "ps -eo pid=,args=")
    found = []
    for line in result.stdout.splitlines():
        fields = line.strip().split(None, 1)
        if len(fields) == 2 and Path(fields[1].split(None, 1)[0]).name == "va":
            found.append((int(fields[0]), fields[1]))
    return found


def verified_va_pid(container, pid, expected_cwd):
    cwd = docker_exec(container, "readlink", f"/proc/{pid}/cwd", check=False)
    argv = docker_exec(container, "cat", f"/proc/{pid}/cmdline", check=False)
    if cwd.returncode or argv.returncode:
        return False
    return cwd.stdout.strip() == expected_cwd and argv.stdout.rstrip("\0").split("\0") == ["/va", "lab.conf"]


def matching_fixture_backends():
    result = command(["ps", "-eo", "pid=,args="])
    target = str((LAB / "server.py").resolve())
    matches = []
    for line in result.stdout.splitlines():
        fields = line.strip().split(None, 1)
        if len(fields) != 2:
            continue
        try:
            argv = shlex.split(fields[1])
        except ValueError:
            continue
        if len(argv) >= 2 and Path(argv[1]).resolve() == Path(target):
            matches.append((int(fields[0]), argv))
    return matches


def ensure_ports_free(reuse_backend=False):
    ports = tuple(port for port in HOST_PORTS if not (reuse_backend and port == 32880))
    for port in ports:
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(("127.0.0.1", port))
            except OSError as exc:
                raise RuntimeError(f"port 127.0.0.1:{port} is occupied; refusing to interfere: {exc}")


def request(path, method="GET", body=None, timeout=5):
    payload = None if body is None else body.encode("utf-8")
    req = urllib.request.Request("http://127.0.0.1:32680" + path, data=payload, method=method)
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=timeout) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", "replace")


def readiness(proc):
    if proc.poll() is not None:
        return "PROCESS_EXITED"
    try:
        return request("/__lab/ready")[0] == 200
    except urllib.error.URLError:
        return False


def backend_count(token):
    req = urllib.request.Request("http://127.0.0.1:32880/__lab/state",
                                 headers={"X-Lab-Admin": token})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=3) as response:
        return json.load(response)["search_requests"]


def backend_ready(token):
    backend_count(token)
    return True


def wait_for(predicate, description, timeout=25):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.1)
    raise TimeoutError(f"timed out waiting for {description}")


def log_lines(path, marker):
    try:
        return [line for line in path.read_text(errors="replace").splitlines() if marker in line]
    except FileNotFoundError:
        return []


def parse_map(line):
    field = re.search(r"pattern-map=([^ ]*)", line)
    if not field or not field.group(1):
        return {}
    result = {}
    for entry in field.group(1).split(","):
        key, value = entry.split(":", 1)
        result[int(key)] = value
    return result


def parse_prepare(line):
    def get(name):
        m = re.search(rf"(?:^| ){re.escape(name)}=([^ ]*)", line)
        return m.group(1) if m else ""
    return {"line": line, "status": get("status"), "profile": get("profile"),
            "generation": int(get("generation") or 0), "database_id": get("database-id"),
            "pattern_map": parse_map(line), "mode": get("mode")}


def parse_scan(line):
    def get(name):
        m = re.search(rf"(?:^| ){re.escape(name)}=([^ ]*)", line)
        return m.group(1) if m else ""
    raw_ids = get("ids").strip("()")
    ids = [int(value) for value in raw_ids.split()] if raw_ids else []
    return {"line": line, "status": get("status"), "profile": get("profile"),
            "generation": int(get("generation") or 0), "count": int(get("count") or 0),
            "ids": ids, "truncated": get("truncated"), "payload": get("payload")}


def read_cases():
    rows = [json.loads(line) for line in (HERE / "cases.jsonl").read_text().splitlines() if line.strip()]
    if len(rows) != 9:
        raise RuntimeError(f"the qualification fixture must contain nine cases, found {len(rows)}")
    return rows


def cleanup_va(container, pid, proc, run_cwd, process_log):
    clean = True
    if pid is not None:
        if verified_va_pid(container, pid, run_cwd):
            result = docker_exec(container, "kill", "-TERM", str(pid), check=False)
            clean = result.returncode == 0
        else:
            # Do not signal a process whose cwd/command no longer proves run ownership.
            clean = not any(item[0] == pid for item in existing_va_pids(container))
    try:
        proc.wait(timeout=8)
    except subprocess.TimeoutExpired:
        # Terminate only the local docker-exec client; never kill an unverified container process.
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            clean = False
    return clean


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--container-id", required=True,
                    help="ID of an already authorized running container; this tool never creates one")
    args = ap.parse_args()
    summary = {"directive": "DCSSF-DOC-028B", "status": "BLOCKED", "container": {},
               "modes": {}, "common_cases": [], "errors": [], "commands": []}
    container = args.container_id
    va_proc = backend_proc = None
    va_pid = None
    run_root = HERE / "run" / (time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-" + uuid.uuid4().hex[:8])
    run_root.mkdir(parents=True, exist_ok=False)
    token = "local-lab-only"
    try:
        summary["container"] = inspect_container(container)
        summary["container"]["mount_check"] = "PASS"
        mount = docker_exec(container, "test", "-r", f"{WORKDIR}/lab.conf", check=False)
        if mount.returncode:
            raise RuntimeError(f"approved container cannot read {WORKDIR}/lab.conf")
        preexisting = existing_va_pids(container)
        if preexisting:
            raise RuntimeError(f"pre-existing VA process(es); refusing to interfere: {preexisting}")
        backend_matches = matching_fixture_backends()
        backend_reuse = False
        if backend_matches:
            if len(backend_matches) != 1:
                raise RuntimeError(f"multiple candidate fixture backends; refusing to choose: {backend_matches}")
            if backend_count(token) < 0:
                raise RuntimeError("identified fixture backend failed its authenticated state check")
            backend_reuse = True
            summary["backend"] = {"mode": "reused-verified-existing-fixture", "pid": backend_matches[0][0],
                                  "state_check": "HTTP 200 authenticated; left running"}
        ensure_ports_free(reuse_backend=backend_reuse)
        summary["commands"].extend([
            "docker inspect --format '{{.Id}}|{{.State.Status}}|{{.Config.Image}}|{{.HostConfig.NetworkMode}}' CONTAINER_ID",
            "docker exec CONTAINER_ID test -r /dcssf-test/labs/sqli-hyperscan/lab.conf",
            "docker exec --workdir /dcssf-test/labs/sqli-hyperscan CONTAINER_ID /va lab.conf",
        ])

        if not backend_reuse:
            backend_dir = run_root / "backend"
            backend_dir.mkdir()
            backend_script = backend_dir / "server.py"
            shutil.copy2(LAB / "server.py", backend_script)
            backend_env = os.environ.copy()
            backend_env["DCSSF_LAB_ADMIN_TOKEN"] = token
            backend_stream = (run_root / "backend.log").open("w")
            backend_proc = subprocess.Popen([sys.executable, str(backend_script)], cwd=backend_dir,
                                            env=backend_env, stdout=backend_stream,
                                            stderr=subprocess.STDOUT)
            summary["backend"] = {"mode": "started-temporary-backend-owned-by-run"}
        wait_for(lambda: backend_ready(token), "synthetic backend", timeout=8)

        log_path = run_root / "va.log"
        log_stream = log_path.open("w")
        docker_args = ["docker", "exec", "--workdir", WORKDIR]
        for key, value in ENV.items():
            docker_args += ["--env", f"{key}={value}"]
        docker_args += [container, "/va", "lab.conf"]
        va_proc = subprocess.Popen(docker_args, stdout=log_stream, stderr=subprocess.STDOUT)
        wait_for(lambda: readiness(va_proc), "VA readiness", timeout=25)
        if va_proc.poll() is not None:
            raise RuntimeError(f"VA process exited {va_proc.returncode}; see {log_path}")
        process_rows = existing_va_pids(container)
        run_cwd = WORKDIR
        owned = []
        for pid, command_line in process_rows:
            if verified_va_pid(container, pid, run_cwd):
                owned.append(pid)
        if len(owned) != 1:
            raise RuntimeError(f"could not uniquely identify this run's VA process: {process_rows}")
        va_pid = owned[0]
        summary["container"]["va_pid_owned_by_run"] = va_pid

        # The first scan proves that an unprepared profile is denied without reaching the backend.
        before = backend_count(token)
        code, body = request("/search", "POST", "q=catalog")
        after = backend_count(token)
        raw = wait_for(lambda: log_lines(log_path, "LAB-HS scan status=")[-1], "fail-closed scan log")
        scan = parse_scan(raw)
        summary["modes"]["fail_closed"] = {"http": code, "backend_delta": after-before,
                                             "scan_status": scan["status"],
                                             "result": "PASS" if code == 403 and after == before else "FAIL"}
        if summary["modes"]["fail_closed"]["result"] != "PASS":
            raise AssertionError(f"unprepared scan was not fail-closed: {summary['modes']['fail_closed']}")

        cases = read_cases()
        expected_hex = {p.encode().hex(): p for p in
                        [item for row in cases for item in row["expected_patterns"]]}

        def prepare(endpoint, key, expected_patterns, expected_status="SUCCESS_NO_MATCH"):
            prior = len(log_lines(log_path, "LAB-HS prepare mode="))
            code, body = request(endpoint)
            lines = wait_for(lambda: (rows if len(rows := log_lines(log_path, "LAB-HS prepare mode=")) > prior else None),
                             f"prepare log for {key}")
            info = parse_prepare(lines[-1])
            actual_map = {value: ident for ident, value in info["pattern_map"].items()}
            wanted = {p.encode().hex() for p in expected_patterns}
            if code != 200 or info["status"] != expected_status:
                raise AssertionError(f"{key} prepare failed: HTTP {code}, {info['line']}")
            if not wanted.issubset(actual_map):
                raise AssertionError(f"{key} pattern-map does not preserve exact patterns: {info}")
            info["http"] = code
            info["body"] = body
            info["pattern_to_id"] = actual_map
            summary["modes"][key] = info
            return info

        def run_cases(stage, info, include_common=True):
            records = []
            stage_dir = run_root / stage
            stage_dir.mkdir(exist_ok=True)
            pattern_to_id = info["pattern_to_id"]
            for row in cases:
                expected_ids = sorted(pattern_to_id[p.encode().hex()] for p in row["expected_patterns"])
                before = backend_count(token)
                prior = len(log_lines(log_path, "LAB-HS scan mode="))
                code, body = request("/search", "POST", row["body"])
                after = backend_count(token)
                lines = wait_for(lambda: (rows if len(rows := log_lines(log_path, "LAB-HS scan mode=")) > prior else None),
                                 f"scan log {stage}/{row['id']}")
                scan = parse_scan(lines[-1])
                delta = after - before
                passed = (code == row["http"] and scan["status"] == row["expected_status"]
                          and sorted(scan["ids"]) == expected_ids and delta == row["backend_delta"]
                          and scan["generation"] == info["generation"])
                if row["backend_delta"]:
                    try:
                        passed = passed and json.loads(body).get("ok") is True
                    except (ValueError, AttributeError):
                        passed = False
                record = {"stage": stage, "id": row["id"], "status": "PASS" if passed else "FAIL",
                          "http": code, "expected_http": row["http"],
                          "scan_status": scan["status"], "expected_scan_status": row["expected_status"],
                          "pattern_ids": scan["ids"], "expected_pattern_ids": expected_ids,
                          "generation": scan["generation"], "backend_before": before,
                          "backend_after": after, "backend_delta": delta}
                case_dir = stage_dir / row["id"]
                case_dir.mkdir(exist_ok=True)
                (case_dir / "response.body").write_text(body)
                (case_dir / "scan.log").write_text(scan["line"] + "\n")
                (case_dir / "result.json").write_text(json.dumps(record, indent=2) + "\n")
                records.append(record)
                if not passed:
                    raise AssertionError(f"case failed: {record}")
            summary["common_cases"].extend(records)
            return records

        # HS-01: serialized static HDB with explicit ordered pattern map.
        ext1 = prepare("/__lab/hs/external/v1/prepare", "HS-01", [p for p in expected_hex.values()])
        if ext1["pattern_to_id"].get(next(p.encode().hex() for p in expected_hex.values() if "OR" in p.upper())) != 0:
            raise AssertionError("external manifest did not preserve pattern 0 as database ID 0")
        if ext1["pattern_to_id"].get(next(p.encode().hex() for p in expected_hex.values() if "UNION" in p.upper())) != 1:
            raise AssertionError("external manifest did not preserve pattern 1 as database ID 1")
        run_cases("HS-01-external-v1", ext1)

        # HS-02: same regex byte strings through the ARS parser and internal compiler.
        int1 = prepare("/__lab/hs/internal/prepare", "HS-02", list(expected_hex.values()))
        run_cases("HS-02-internal-v1", int1)
        old_internal_generation = int1["generation"]
        extra_pattern = r"\bDROP\s+TABLE\b"
        backend_before_add = backend_count(token)
        add_query = urllib.parse.urlencode({"pattern": extra_pattern})
        code, body = request("/__lab/hs/internal/add-pattern?" + add_query)
        backend_after_add = backend_count(token)
        if code != 404 or backend_after_add != backend_before_add:
            raise AssertionError(f"ARS SET mutation trigger failed: HTTP {code} {body}")
        membership_url = "/__lab/hs/internal/membership?pattern=" + urllib.parse.quote(extra_pattern, safe="")
        membership_code, membership_body = request(membership_url)
        int2 = prepare("/__lab/hs/internal/prepare", "HS-02-internal-rebuild",
                       list(expected_hex.values()))
        if int2["generation"] <= old_internal_generation:
            raise AssertionError("internal SET mutation did not publish a newer generation")
        extra_id_internal = int2["pattern_to_id"].get(extra_pattern.encode().hex())
        before = backend_count(token)
        prior = len(log_lines(log_path, "LAB-HS scan mode="))
        code, body = request("/search", "POST", "q=DROP TABLE")
        after = backend_count(token)
        lines = wait_for(lambda: (rows if len(rows := log_lines(log_path, "LAB-HS scan mode=")) > prior else None),
                         "internal replacement scan")
        scan = parse_scan(lines[-1])
        dynamic_pass = (membership_code == 200 and membership_body == "SET_MEMBER"
                        and extra_id_internal is not None and code == 403 and scan["status"] == "SUCCESS_MATCH"
                        and scan["ids"] == [extra_id_internal] and scan["generation"] == int2["generation"]
                        and before == after)
        dynamic_blocked = (code == 200 and scan["status"] == "SUCCESS_NO_MATCH"
                           and scan["generation"] == int2["generation"] and after == before + 1)
        rec = {"membership_http": membership_code, "membership_body": membership_body,
               "scan_http": code, "scan_status": scan["status"], "pattern_ids": scan["ids"],
               "expected_pattern_id": extra_id_internal, "generation": scan["generation"],
               "backend_delta": after-before}
        if not (dynamic_pass or dynamic_blocked):
            raise AssertionError(f"internal SET rebuild behavior inconsistent: {rec}")
        summary["modes"]["HS-02-internal-update"] = {
            **int2, "probe": rec,
            "status": "PASS" if dynamic_pass else "BLOCKED",
            "limitation": None if dynamic_pass else
                ("The ARS fixture did not expose the requested runtime SET member (membership check: "
                 f"HTTP {membership_code} {membership_body}); prepare generation advanced, but pattern-map "
                 "and scan behavior retained only the original SET snapshot.")}

        # HS-03: reload the same external profile in-process with a distinct serialized DB.
        ext1_again = prepare("/__lab/hs/external/v1/prepare", "HS-03-external-v1", list(expected_hex.values()))
        before = backend_count(token)
        prior = len(log_lines(log_path, "LAB-HS scan mode="))
        code, body = request("/search", "POST", "q=DROP TABLE")
        after = backend_count(token)
        lines = wait_for(lambda: (rows if len(rows := log_lines(log_path, "LAB-HS scan mode=")) > prior else None),
                         "external v1 distinguishing scan")
        scan = parse_scan(lines[-1])
        if not (code == 200 and scan["status"] == "SUCCESS_NO_MATCH" and after == before + 1):
            raise AssertionError("v1 profile unexpectedly matched the v2-only teaching probe")
        run_cases("HS-03-external-v1", ext1_again)
        ext2 = prepare("/__lab/hs/external/v2/prepare", "HS-03-external-v2",
                       list(expected_hex.values()) + [extra_pattern])
        if ext2["generation"] <= ext1_again["generation"]:
            raise AssertionError("external replacement did not increment generation")
        run_cases("HS-03-external-v2", ext2)
        extra_id_external = ext2["pattern_to_id"][extra_pattern.encode().hex()]
        before = backend_count(token)
        prior = len(log_lines(log_path, "LAB-HS scan mode="))
        code, body = request("/search", "POST", "q=DROP TABLE")
        after = backend_count(token)
        lines = wait_for(lambda: (rows if len(rows := log_lines(log_path, "LAB-HS scan mode=")) > prior else None),
                         "external v2 distinguishing scan")
        scan = parse_scan(lines[-1])
        if not (code == 403 and scan["status"] == "SUCCESS_MATCH" and scan["ids"] == [extra_id_external]
                and after == before and scan["generation"] == ext2["generation"]):
            raise AssertionError("v2 profile did not change behavior to an inline block")

        # Failed replacement must preserve v2's published generation and scan behavior.
        prepare_count = len(log_lines(log_path, "LAB-HS prepare mode="))
        bad_code, bad_body = request("/__lab/hs/external/bad-reload")
        bad_lines = wait_for(lambda: (rows if len(rows := log_lines(log_path, "LAB-HS prepare mode=")) > prepare_count else None),
                             "failed external replacement result")
        bad = parse_prepare(bad_lines[-1])
        if bad_code != 503 or bad["status"] not in ("DESERIALIZE_ERROR", "INCOMPATIBLE_DATABASE"):
            raise AssertionError(f"corrupt replacement was not rejected: HTTP {bad_code}, {bad}")
        before = backend_count(token)
        prior = len(log_lines(log_path, "LAB-HS scan mode="))
        code, body = request("/search", "POST", "q=DROP TABLE")
        after = backend_count(token)
        lines = wait_for(lambda: (rows if len(rows := log_lines(log_path, "LAB-HS scan mode=")) > prior else None),
                         "preserved-profile scan")
        scan = parse_scan(lines[-1])
        if not (code == 403 and scan["status"] == "SUCCESS_MATCH" and scan["ids"] == [extra_id_external]
                and scan["generation"] == ext2["generation"] and after == before):
            raise AssertionError("failed replacement did not preserve the published profile")
        summary["modes"]["HS-03-failed-update"] = {
            "http": bad_code, "body": bad_body, "status": bad["status"],
            "preserved_generation": scan["generation"], "expected_generation": ext2["generation"],
            "subsequent_scan": scan["status"], "backend_delta": after-before, "result": "PASS"}

        # Negative path distinction: missing file and invalid regex compile fail closed.
        prep_count = len(log_lines(log_path, "LAB-HS prepare mode="))
        missing_code, _ = request("/__lab/hs/external/missing")
        missing_lines = wait_for(lambda: (rows if len(rows := log_lines(log_path, "LAB-HS prepare mode=")) > prep_count else None),
                                 "missing database result")
        missing = parse_prepare(missing_lines[-1])
        if missing_code != 503 or missing["status"] != "PROFILE_NOT_FOUND":
            raise AssertionError(f"missing HDB error was not distinguished: {missing_code} {missing}")
        prep_count = len(log_lines(log_path, "LAB-HS prepare mode="))
        invalid_code, _ = request("/__lab/hs/internal/invalid")
        invalid_lines = wait_for(lambda: (rows if len(rows := log_lines(log_path, "LAB-HS prepare mode=")) > prep_count else None),
                                 "invalid regex result")
        invalid = parse_prepare(invalid_lines[-1])
        if invalid_code != 503 or invalid["status"] != "COMPILE_ERROR":
            raise AssertionError(f"invalid regex error was not distinguished: {invalid_code} {invalid}")

        limit_count = len(log_lines(log_path, "LAB-HS limit status="))
        limit_code, limit_body = request("/__lab/hs/limit")
        limit_lines = wait_for(lambda: (rows if len(rows := log_lines(log_path, "LAB-HS limit status=")) > limit_count else None),
                               "result-limit probe")
        limit_line = limit_lines[-1]
        if limit_code != 200 or "status=SUCCESS_MATCH" not in limit_line or "count=1" not in limit_line or "truncated=#t" not in limit_line:
            raise AssertionError(f"result limit did not report truncated collection: {limit_code} {limit_line}")
        summary["modes"]["result_limit"] = {"http": limit_code, "line": limit_line,
                                              "conclusion": "scan terminates at the first callback beyond the cap; retained list is incomplete"}
        summary["status"] = ("BLOCKED" if any(value.get("status") == "BLOCKED"
                                                for value in summary["modes"].values())
                              else "PASS")
    except Exception as exc:
        summary["errors"].append(f"{type(exc).__name__}: {exc}")
        summary["status"] = "FAIL"
    finally:
        cleanup_ok = True
        if va_proc is not None:
            cleanup_ok = cleanup_va(container, va_pid, va_proc, WORKDIR, run_root / "va.log")
        if backend_proc is not None:
            backend_proc.terminate()
            try:
                backend_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                backend_proc.kill()
                backend_proc.wait()
                cleanup_ok = False
        for stream_name in ("log_stream", "backend_stream"):
            stream = locals().get(stream_name)
            if stream is not None:
                stream.close()
        if summary.get("backend", {}).get("mode") == "reused-verified-existing-fixture":
            summary["backend"]["cleanup"] = "pre-existing operator service preserved"
        summary["cleanup"] = "PASS" if cleanup_ok else "BLOCKED"
        summary["run_directory"] = str(run_root)
        (run_root / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        print(f"MACHINE_RESULT {run_root / 'summary.json'}")
    return 0 if summary["status"] == "PASS" and summary.get("cleanup") == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
