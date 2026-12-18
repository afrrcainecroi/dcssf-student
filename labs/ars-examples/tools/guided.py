#!/usr/bin/env python3
"""Manual lifecycle for one isolated ARS micro-example; never a qualification runner."""
import argparse
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
IMAGE = "francoarcieri/dcssf:07.05"
ADMIN_PREFIX = "ars-examples-guided-"
ENV = {
    "GUILE_LOAD_PATH": "/new_devs/usr/local/mtfa-guile-libs/share/guile/site/3.0/",
    "GUILE_LOAD_COMPILED_PATH": "/new_devs/usr/local/mtfa-guile-libs/",
    "LD_LIBRARY_PATH": "/new_devs/usr/local/mtfa-guile-libs/lib/:/new_devs/usr/local/shared/lib/",
}
CATEGORIES = ("ips", "set-ip", "urlset", "dictionary", "ids", "operators", "cooperation")


def fail(message):
    raise RuntimeError(message)


def load_catalog():
    return json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))


def session_dir(session_id):
    if not re.fullmatch(r"[0-9a-f]{32}", session_id):
        fail("session must be the 32-character ID printed by prepare")
    run_root = ROOT / "run"
    if run_root.is_symlink():
        fail("refusing symlink run directory")
    guided_root = run_root / "guided"
    if guided_root.is_symlink():
        fail("refusing symlink guided session directory")
    target = run_root / "guided" / session_id
    resolved = target.resolve()
    if run_root.resolve() not in resolved.parents:
        fail("session directory escaped the laboratory run root")
    return target


def read_state(path):
    if path.is_symlink() or not path.is_dir():
        fail(f"not an owned guided session directory: {path}")
    state_file = path / "session.json"
    if state_file.is_symlink() or not state_file.is_file():
        fail("guided session metadata missing or unsafe")
    state = json.loads(state_file.read_text(encoding="utf-8"))
    if state.get("session_id") != path.name or state.get("owner") != "ars-examples-guided":
        fail("session metadata ownership mismatch")
    if state.get("container") != f"dcssf-guided-{path.name}":
        fail("session container name does not match its ownership ID")
    if state.get("admin_token") != ADMIN_PREFIX + path.name:
        fail("session backend token does not match its ownership ID")
    if state.get("category") not in CATEGORIES:
        fail("session category is invalid")
    expected_ports, expected_frontend = category_ports(state.get("category", ""))
    if state.get("support_ports") != expected_ports or state.get("frontend_port") != expected_frontend:
        fail("session listener profile does not match the category configuration")
    if not isinstance(state.get("backend_port"), int) or not 1 <= state["backend_port"] <= 65535 or state["backend_port"] in expected_ports:
        fail("session backend port is invalid or overlaps a DCSSF listener")
    fixture_expected = path / "fixture"
    report_expected = fixture_expected / state.get("category", "") / "run" / "reports"
    if Path(state.get("fixture_root", "")) != fixture_expected or fixture_expected.is_symlink():
        fail("fixture path does not match the owned session")
    if Path(state.get("report_root", "")) != report_expected or report_expected.is_symlink():
        fail("report path does not match the owned session")
    return state


def write_state(path, state):
    tmp = path / "session.json.tmp"
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path / "session.json")


def free_port(port):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False


def diagnose_port(port):
    for cmd in (["ss", "-ltnp", f"sport = :{port}"], ["lsof", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN"]):
        if shutil.which(cmd[0]):
            try:
                p = subprocess.run(cmd, capture_output=True, text=True, timeout=2, check=False)
                detail = (p.stdout or p.stderr).strip()
                if detail:
                    return detail[:800]
            except (OSError, subprocess.TimeoutExpired):
                pass
    return "owner unavailable (ss/lsof missing or permission denied)"


def category_ports(category):
    conf = (ROOT / category / "examples.conf").read_text(encoding="utf-8")
    values = {}
    for key in ("ListenPort", "VA_HwAgentPort", "VA_SwAgentPort", "VA_KAM_CommandPort"):
        match = re.search(rf"^LbUser_{key}=(\d+)$", conf, re.M)
        if match:
            values[key] = int(match.group(1))
    for key in ("Initialize", "VA_TraceDomain"):
        match = re.search(rf"^LbUser_{key}=127\.0\.0\.1:(\d+)$", conf, re.M)
        if match:
            values[key] = int(match.group(1))
    vals = list(values.values())
    if len(vals) != 6 or len(set(vals)) != 6:
        fail(f"{category}: cannot derive six distinct listener/control ports from examples.conf")
    if "LbUser_ListenIp=127.0.0.1" not in conf or "LbUser_OutIp=127.0.0.1" not in conf:
        fail(f"{category}: fixture is not loopback-bound")
    return sorted(set(vals)), values["ListenPort"]


def http_request(url, method="GET", headers=None, body=None, source_port=None, timeout=4):
    data = body.encode() if isinstance(body, str) else body
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    handlers = [urllib.request.ProxyHandler({})]
    if source_port:
        class BoundHTTP(urllib.request.HTTPHandler):
            def http_open(self, request):
                return self.do_open(lambda host, **kwargs: http.client.HTTPConnection(
                    host, source_address=("127.0.0.1", source_port), **kwargs), request)
        handlers.append(BoundHTTP())
    opener = urllib.request.build_opener(*handlers)
    try:
        with opener.open(req, timeout=timeout) as response:
            return response.status, response.read().decode(errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode(errors="replace")


def backend_state(port, token):
    code, body = http_request(f"http://127.0.0.1:{port}/__lab/state", headers={"X-Lab-Admin": token})
    if code != 200:
        fail(f"backend state endpoint returned HTTP {code}")
    return json.loads(body)


def proc_start_time(pid):
    raw = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
    rest = raw[raw.rfind(")") + 2:].split()
    return rest[19]


def owned_backend(pid, start_time, token):
    try:
        if proc_start_time(pid) != str(start_time):
            return False
        args = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
        args = [x.decode(errors="replace") for x in args if x]
        env = Path(f"/proc/{pid}/environ").read_bytes().split(b"\0")
        owner_env = f"DCSSF_LAB_ADMIN_TOKEN={token}".encode()
        return (len(args) >= 3 and Path(args[1]).resolve() == (ROOT / "backend.py").resolve()
                and args[2] == "--listen-fd" and owner_env in env)
    except (OSError, IndexError, ValueError):
        return False


def process_exists(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def container_owned(state):
    name = state.get("container")
    if not name:
        return False, ""
    try:
        p = subprocess.run(["docker", "inspect", name], capture_output=True, text=True, timeout=4, check=False)
        if p.returncode != 0:
            message=(p.stderr or p.stdout).strip()
            if "No such object" in message or "no such container" in message.lower():
                return False, "absent"
            return False, f"inspect_error: {message[:500] or 'Docker inspect failed'}"
        data = json.loads(p.stdout)[0]
        labels = data.get("Config", {}).get("Labels", {})
        valid = (labels.get("dcssf.lab") == "ars-examples-guided" and
                 labels.get("dcssf.session") == state["session_id"])
        return valid, data.get("State", {}).get("Status", "")
    except (OSError, subprocess.SubprocessError, ValueError, IndexError) as exc:
        return False, f"inspect_error: {exc}"


def collect_container_logs(state):
    owned, status = container_owned(state)
    if not owned:
        return
    result = subprocess.run(["docker", "logs", state["container"]], capture_output=True,
                            text=True, timeout=8, check=False)
    with open(state["va_log"], "w", encoding="utf-8") as log:
        log.write(result.stdout or "")
        log.write(result.stderr or "")


def prepare(args):
    catalog = load_catalog()
    if args.category not in CATEGORIES:
        fail("unknown category")
    case = next((x for x in catalog["examples"] if x["id"] == args.id and x["category"] == args.category), None)
    if case is None:
        fail(f"example ID {args.id} does not belong to category {args.category}")
    ports, frontend_port = category_ports(args.category)
    case_source_ports = sorted({step["source_port"] for step in case.get("steps", []) if step.get("source_port")})
    conflicts = [p for p in ports + case_source_ports if not free_port(p)]
    if conflicts:
        details = {str(p): diagnose_port(p) for p in conflicts}
        fail(f"listener/control/source port conflict; no process was stopped: {details}")
    run_root = ROOT / "run"
    if run_root.is_symlink():
        fail("refusing symlink run directory")
    run_root.mkdir(exist_ok=True)
    guided_root = run_root / "guided"
    guided_root.mkdir(exist_ok=True)
    if guided_root.is_symlink():
        fail("refusing symlink guided session directory")
    reserved = set(ports + case_source_ports)
    backend_port = None
    for _ in range(32):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            candidate = sock.getsockname()[1]
        if candidate not in reserved:
            backend_port = candidate
            break
    if backend_port is None:
        fail("could not select an unreserved loopback backend port")
    sid = uuid.uuid4().hex
    path = guided_root / sid
    path.mkdir()
    fixture_root = path / "fixture"
    fixture_root.mkdir()
    category_root = fixture_root / args.category
    category_root.mkdir()
    shutil.copy2(ROOT / "empty.scm", fixture_root / "empty.scm")
    shutil.copy2(ROOT / args.category / "examples.conf", category_root / "examples.conf")
    report_root = category_root / "run" / "reports"
    report_root.mkdir(parents=True)
    policy = (ROOT / args.category / "examples.ars").read_text(encoding="utf-8")
    if "127.0.0.1:32950" not in policy:
        fail("fixture lacks the documented backend endpoint placeholder")
    policy = policy.replace("127.0.0.1:32950", f"127.0.0.1:{backend_port}")
    policy += (f'\nDEFINE IPS "guided_policy_canary_{sid}"\n'
               f'    CONDITION http.url is "/__lab/guided/{sid}/policy"\n'
               '    ACTION ANSWER 418 "GUIDED-POLICY-LOADED"\n;\n'
               f'DEFINE IPS "guided_forward_canary_{sid}"\n'
               f'    CONDITION http.url is "/__lab/guided/{sid}/forward"\n'
               f'    ACTION tcp.redirect "127.0.0.1:{backend_port}"\n;\n')
    (category_root / "examples.ars").write_text(policy, encoding="utf-8")
    state = {
        "owner": "ars-examples-guided", "session_id": sid, "category": args.category,
        "example_id": args.id, "image": IMAGE, "frontend_port": frontend_port,
        "support_ports": ports, "backend_port": backend_port, "container": f"dcssf-guided-{sid}",
        "source_ports": case_source_ports,
        "admin_token": ADMIN_PREFIX + sid,
        "fixture_root": str(fixture_root), "report_root": str(report_root),
        "created_at": int(time.time()), "backend_pid": None, "backend_start_time": None,
        "backend_log": str(path / "backend.log"), "va_log": str(path / "va.log"),
    }
    write_state(path, state)
    print(sid)


def backend_start(args):
    path = session_dir(args.session)
    state = read_state(path)
    if state.get("backend_pid") and owned_backend(state["backend_pid"], state.get("backend_start_time"), state["admin_token"]):
        fail("this session already owns a live backend")
    port = state["backend_port"]
    try:
        reservation = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        reservation.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        reservation.bind(("127.0.0.1", port))
        reservation.listen(16)
    except OSError as exc:
        fail(f"backend port 127.0.0.1:{port} is occupied; no process was stopped: {diagnose_port(port)} ({exc})")
    env = os.environ.copy()
    env["DCSSF_LAB_ADMIN_TOKEN"] = state["admin_token"]
    with open(state["backend_log"], "w", encoding="utf-8") as log:
        proc = subprocess.Popen([sys.executable, str(ROOT / "backend.py"), "--listen-fd", str(reservation.fileno())],
                                stdout=log, stderr=subprocess.STDOUT, env=env, pass_fds=(reservation.fileno(),),
                                close_fds=True, start_new_session=True)
    reservation.close()
    state["backend_pid"] = proc.pid
    try:
        state["backend_start_time"] = proc_start_time(proc.pid)
    except OSError:
        proc.terminate()
        fail("cannot record backend process identity")
    write_state(path, state)
    deadline = time.monotonic() + 6
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            fail(f"owned backend exited with status {proc.returncode}; inspect {state['backend_log']}")
        try:
            backend_state(port, state["admin_token"])
            print(f"BACKEND_READY 127.0.0.1:{port} PID={proc.pid}")
            return
        except Exception:
            time.sleep(.1)
    fail(f"backend readiness timeout at 127.0.0.1:{port}; inspect {state['backend_log']}")


def show_port(args):
    state = read_state(session_dir(args.session))
    if args.component == "backend":
        print(state["backend_port"])
    elif args.component == "va":
        print(state["frontend_port"])
    elif args.component == "source":
        if len(state.get("source_ports", [])) != 1:
            fail("this exercise has no single source port; inspect its request sequence")
        print(state["source_ports"][0])
    else:
        print(" ".join(str(p) for p in state["support_ports"]))


def va_start(args):
    path = session_dir(args.session)
    state = read_state(path)
    if not state.get("backend_pid") or not owned_backend(state["backend_pid"], state.get("backend_start_time"), state["admin_token"]):
        fail("start the backend owned by this session first")
    if shutil.which("docker") is None:
        fail("Docker CLI not found; no container started")
    conflicts = [p for p in state["support_ports"] if not free_port(p)]
    if conflicts:
        fail(f"DCSSF support port conflict; no process was stopped: " +
             str({str(p): diagnose_port(p) for p in conflicts}))
    fixture = Path(state["fixture_root"])
    report = Path(state["report_root"])
    name = state["container"]
    cmd = ["docker", "run", "--detach", "--name", name,
           "--label", "dcssf.lab=ars-examples-guided", "--label", f"dcssf.session={state['session_id']}",
           "--net", "host",
           "--mount", f"type=bind,src={fixture},dst=/lab,readonly",
           "--mount", f"type=bind,src={report},dst=/lab/{state['category']}/run/reports",
           "--workdir", f"/lab/{state['category']}"]
    for key, value in ENV.items():
        cmd += ["--env", f"{key}={value}"]
    cmd += ["--entrypoint", "/va", IMAGE, "examples.conf"]
    with open(state["va_log"], "w", encoding="utf-8") as log:
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=log, text=True, timeout=30, check=False)
    if result.returncode != 0:
        fail(f"owned DCSSF container did not start (docker status {result.returncode}); see {state['va_log']}")
    state["container_started"] = True
    write_state(path, state)
    deadline = time.monotonic() + 20
    frontend = state["frontend_port"]
    while time.monotonic() < deadline:
        owned, status = container_owned(state)
        if not owned:
            fail(f"guided DCSSF container ownership check failed (state {status}); inspect {state['va_log']}")
        if status != "running":
            collect_container_logs(state)
            fail(f"guided DCSSF container exited during startup (state {status}); inspect {state['va_log']}")
        try:
            with socket.create_connection(("127.0.0.1", frontend), timeout=.25):
                break
        except OSError:
            time.sleep(.15)
    else:
        collect_container_logs(state)
        fail(f"DCSSF did not listen on 127.0.0.1:{frontend}; inspect {state['va_log']}")
    collect_container_logs(state)
    base = f"http://127.0.0.1:{frontend}"
    code, body = http_request(base + f"/__lab/guided/{state['session_id']}/policy")
    if code != 418 or "GUIDED-POLICY-LOADED" not in body:
        fail(f"policy canary failed: HTTP {code}, body={body[:160]!r}; inspect {state['va_log']}")
    before = backend_state(state["backend_port"], state["admin_token"])["total"]
    code, body = http_request(base + f"/__lab/guided/{state['session_id']}/forward")
    delta = backend_state(state["backend_port"], state["admin_token"])["total"] - before
    if code != 200 or "ars-examples" not in body or delta != 1:
        fail(f"forwarding canary failed: HTTP {code}, backend delta {delta}; inspect {state['va_log']}")
    code, body = http_request(f"http://127.0.0.1:{state['backend_port']}/__lab/reset", headers={"X-Lab-Admin": state["admin_token"]})
    if code != 200 or '"reset":true' not in body:
        fail("could not reset backend counters after bootstrap canary")
    state["bootstrap"] = {"container_owned": True, "frontend_listener": True,
                          "policy_canary": "PASS", "forwarding_canary": "PASS", "backend_reset": "PASS"}
    write_state(path, state)
    print(f"DCSSF_READY http://127.0.0.1:{frontend} CONFIG=examples.conf POLICY=examples.ars CONTAINER={name}")
    print(f"BOOTSTRAP policy=PASS forwarding=PASS backend_reset=PASS; inspect {state['va_log']}")


def wait_for_report(report_root, spec, run_id, old_mtime=None):
    if not spec:
        return True
    name = spec["file"]
    if Path(name).name != name or name in ("", ".", ".."):
        fail(f"report name is not a basename: {name!r}")
    path = report_root / name
    old = (path.stat().st_mtime_ns if path.exists() else 0) if old_mtime is None else old_mtime
    marker = spec.get("marker", "").format(run=run_id)
    deadline = time.monotonic() + spec.get("timeout_seconds", 5)
    while time.monotonic() < deadline:
        try:
            if path.is_file() and path.stat().st_mtime_ns > old and marker in path.read_text(errors="replace"):
                return True
        except OSError:
            pass
        time.sleep(.1)
    return False


def client(args):
    path = session_dir(args.session)
    state = read_state(path)
    if not state.get("bootstrap", {}).get("policy_canary"):
        fail("start DCSSF and verify the lab policy before running the client")
    catalog = load_catalog()
    case = next(c for c in catalog["examples"] if c["id"] == state["example_id"])
    base = f"http://127.0.0.1:{state['frontend_port']}"
    report_root = Path(state["report_root"])
    failed = False
    probe = case.get("runtime_mode") == "observe-only"
    report_spec = case.get("report")
    report_file = report_root / report_spec["file"] if report_spec else None
    report_old = report_file.stat().st_mtime_ns if report_file and report_file.exists() else 0
    for n, step in enumerate(case.get("steps", []), 1):
        wait_spec = step.get("wait_report")
        wait_file = report_root / wait_spec["file"] if wait_spec else None
        wait_old = wait_file.stat().st_mtime_ns if wait_file and wait_file.exists() else 0
        before = backend_state(state["backend_port"], state["admin_token"])["total"] if "backend_delta" in step else None
        suffix = step["path"].format(run=state["session_id"])
        headers = {k: v.format(run=state["session_id"]) for k, v in step.get("headers", {}).items()}
        body = step.get("body")
        if isinstance(body, str):
            body = body.format(run=state["session_id"])
        count = step.get("parallel", 1)
        if count > 1:
            # Keep the educational probe bounded by the count already declared in the catalog.
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=min(count, 16)) as pool:
                replies = list(pool.map(lambda _: http_request(base + suffix, step.get("method", "GET"), headers, body,
                                                               step.get("source_port")), range(count)))
            code, response = replies[0]
            print(f"STEP {n}: {count} requests; statuses={[x[0] for x in replies]}; first_body={response[:300]!r}")
        else:
            code, response = http_request(base + suffix, step.get("method", "GET"), headers, body, step.get("source_port"))
            print(f"STEP {n}: HTTP {code}; body={response[:500]!r}")
        delta = None
        if before is not None:
            delta = backend_state(state["backend_port"], state["admin_token"])["total"] - before
            print(f"         backend_delta={delta}; catalog_delta={step['backend_delta']}")
        if not probe:
            expected_status = step.get("status")
            expected_body = step.get("body_contains")
            if expected_status is not None and code != expected_status:
                print(f"         OBSERVATION DIFF: expected HTTP {expected_status}")
                failed = True
            if expected_body and expected_body not in response:
                print(f"         OBSERVATION DIFF: expected body marker {expected_body!r}")
                failed = True
            if delta is not None and delta != step["backend_delta"]:
                print(f"         OBSERVATION DIFF: expected backend delta {step['backend_delta']}")
                failed = True
        else:
            print("         PROBE EXECUTED — ORACLE PENDING; observations are not classified as PASS/FAIL")
        if step.get("wait_report"):
            ok = wait_for_report(report_root, step["wait_report"], state["session_id"], wait_old)
            spec = step["wait_report"]
            print(f"         REPORT {spec['file']}: {'observed fresh marker' if ok else 'marker not observed before timeout'} {spec.get('marker','').format(run=state['session_id'])!r}")
            if not ok and not probe:
                failed = True
        absent = step.get("report_absent")
        if absent:
            name = absent["file"]
            report = report_root / name
            marker = absent["marker"].format(run=state["session_id"])
            deadline = time.monotonic() + absent.get("quiet_seconds", .5)
            found = False
            while time.monotonic() < deadline:
                if report.is_file() and marker in report.read_text(errors="replace"):
                    found = True
                    break
                time.sleep(.05)
            print(f"         REPORT ABSENCE {name}/{marker}: {'UNEXPECTEDLY PRESENT' if found else 'not observed in window'}")
            if found and not probe:
                failed = True
    if case.get("report"):
        spec = case["report"]
        ok = wait_for_report(report_root, spec, state["session_id"], report_old)
        print(f"REPORT {spec['file']}: {'observed fresh marker' if ok else 'marker not observed before timeout'}")
        if not ok and not probe:
            failed = True
    print("DIDACTIC OBSERVATION ONLY — use run_suite.py separately for formal suite qualification")
    return 1 if failed else 0


def observe(args):
    path = session_dir(args.session)
    state = read_state(path)
    collect_container_logs(state)
    print(f"BACKEND http://127.0.0.1:{state['backend_port']}")
    if state.get("backend_pid") and owned_backend(state["backend_pid"], state.get("backend_start_time"), state["admin_token"]):
        current = backend_state(state["backend_port"], state["admin_token"])
        print(f"RICHIESTE RICEVUTE: {current['total']}")
        for request in current["requests"]:
            print(f"  {request['method']} {request['path']}?{request['query']}")
    else:
        print("Backend is not running as the process recorded by this session.")
    report_root = Path(state["report_root"])
    deadline = time.monotonic() + max(0, args.wait)
    while args.wait and not any(p.is_file() for p in report_root.iterdir()) and time.monotonic() < deadline:
        time.sleep(.1)
        collect_container_logs(state)
    if not any(report_root.iterdir()):
        print("REPORT: nessuno presente")
    for report in sorted(report_root.iterdir()):
        if report.is_file() and not report.is_symlink():
            print(f"REPORT {report.name}: {report.read_text(errors='replace')[:2000].strip()}")
    if state.get("backend_log") and Path(state["backend_log"]).is_file():
        log = Path(state["backend_log"]).read_text(errors="replace").splitlines()
        print("ULTIME RICHIESTE BACKEND:")
        for line in log[-12:]:
            if line.strip():
                print("  " + line)


def cleanup(args):
    path = session_dir(args.session)
    state = read_state(path)
    collect_container_logs(state)
    owned, status = container_owned(state)
    if status != "absent":
        if not owned:
            fail(f"refusing to stop container without matching session labels: {state.get('container')}")
        if status not in {"exited", "dead"}:
            p = subprocess.run(["docker", "stop", "--time", "5", state["container"]],
                               capture_output=True, text=True, timeout=12, check=False)
            if p.returncode != 0:
                fail(f"owned container stop failed; inspect Docker output: {p.stderr.strip()}")
        owned_after, status_after = container_owned(state)
        if not owned_after or status_after not in {"exited", "dead"}:
            fail(f"owned container did not reach a stopped state ({status_after}); session artifacts retained")
        p = subprocess.run(["docker", "rm", state["container"]], capture_output=True, text=True, timeout=8, check=False)
        if p.returncode != 0:
            fail(f"could not remove owned stopped container; session artifacts retained: {p.stderr.strip()}")
        print(f"Stopped and removed owned container {state['container']} (labels verified).")
    pid = state.get("backend_pid")
    if pid and owned_backend(pid, state.get("backend_start_time"), state["admin_token"]):
        os.kill(pid, signal.SIGTERM)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and owned_backend(pid, state.get("backend_start_time"), state["admin_token"]):
            time.sleep(.1)
        if owned_backend(pid, state.get("backend_start_time"), state["admin_token"]):
            os.kill(pid, signal.SIGKILL)
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline and owned_backend(pid, state.get("backend_start_time"), state["admin_token"]):
                time.sleep(.1)
        if owned_backend(pid, state.get("backend_start_time"), state["admin_token"]):
            fail(f"owned backend PID {pid} did not stop; session artifacts retained")
        print(f"Stopped owned backend PID {pid} (PID, start time and command verified).")
    elif pid:
        if process_exists(pid):
            fail(f"PID {pid} exists but its recorded command/start-time/session token do not match; refusing to signal it or remove session artifacts")
        print("Recorded backend PID is no longer present; no process was signalled.")
    check_ports = sorted(set(state["support_ports"] + state.get("source_ports", []) + [state["backend_port"]]))
    conflicts = [port for port in check_ports if not free_port(port)]
    if conflicts:
        fail(f"resources are stopped but port(s) remain occupied; artifacts retained and no other owner was stopped: "
             f"{ {str(port): diagnose_port(port) for port in conflicts} }")
    print("PORTS_FREE", " ".join(str(port) for port in check_ports))
    if args.keep_artifacts:
        print(f"Session logs/reports retained at {path}")
    else:
        shutil.rmtree(path)
        print("Removed this session's fixture, reports, logs and metadata.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare", help="prepare an isolated guided exercise")
    p.add_argument("--category", choices=CATEGORIES, required=True)
    p.add_argument("--id", required=True)
    p.set_defaults(func=prepare)
    p = sub.add_parser("port", help="print a session port for direct HTTP requests")
    p.add_argument("--session", required=True)
    p.add_argument("--component", choices=("backend", "va", "source", "support"), required=True)
    p.set_defaults(func=show_port)
    for name, func, help_text in (
        ("backend-start", backend_start, "start this session's loopback backend"),
        ("dcssf-start", va_start, "start this session's owned Docker DCSSF instance and verify the lab policy"),
        ("va-start", va_start, "legacy internal alias for dcssf-start"),
        ("client", client, "send the catalogued example requests and display observations"),
        ("observe", observe, "show this session's backend counters, reports and log paths"),
        ("cleanup", cleanup, "stop only this session's resources and remove its artifacts"),
    ):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("--session", required=True)
        if name == "cleanup":
            p.add_argument("--keep-artifacts", action="store_true")
        if name == "observe":
            p.add_argument("--wait", type=float, default=0, help="wait up to this many seconds for the first report")
        p.set_defaults(func=func)
    args = parser.parse_args()
    try:
        return args.func(args) or 0
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
