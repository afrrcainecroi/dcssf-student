#!/usr/bin/env python3
"""Start/stop/status for the Python applications in a DCSSF DOC-002 lab."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
PROFILES = json.loads((ROOT / "tools/profiles.json").read_text())

def admin_request(port, path, method="GET"):
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}", method=method,
        headers={"X-Lab-Admin": os.environ.get("DCSSF_LAB_ADMIN_TOKEN", "local-lab-only")})
    with urllib.request.urlopen(req, timeout=1) as response:
        return response.read()

def start(name):
    profile = PROFILES[name]
    scenario = ROOT / name
    pid_file = scenario / "run/servers.json"
    if pid_file.exists():
        raise SystemExit(f"{name}: stato PID già presente; eseguire stop o controllare i processi")
    (scenario / "run").mkdir(parents=True, exist_ok=True)
    procs = []
    token = os.environ.get("DCSSF_LAB_ADMIN_TOKEN", "local-lab-only")
    for service in profile["services"]:
        port = service["port"]
        try:
            admin_request(port, "/__lab/state")
        except Exception:
            pass
        else:
            raise SystemExit(f"porta {port} già occupata da una fixture compatibile")
        log = (scenario / f"run/{service['role']}.log").open("a", encoding="utf-8")
        env = os.environ.copy()
        env["DCSSF_LAB_ADMIN_TOKEN"] = token
        proc = subprocess.Popen(
            [sys.executable, str(ROOT / "server/org_app.py"), "--role", service["role"],
             "--port", str(port), "--log", str(scenario / f"run/{service['role']}.jsonl")],
            cwd=scenario, env=env, stdout=log, stderr=subprocess.STDOUT,
            start_new_session=True)
        procs.append({"pid": proc.pid, "role": service["role"], "port": port})
    pid_file.write_text(json.dumps(procs, indent=2) + "\n")
    time.sleep(0.25)
    alive = [p for p in procs if _alive(p["pid"])]
    if len(alive) != len(procs):
        stop(name)
        raise SystemExit(f"{name}: avvio incompleto; consultare run/*.log")
    print(f"{name}: {len(procs)} server attivi su loopback")

def _alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False

def stop(name):
    scenario = ROOT / name
    pid_file = scenario / "run/servers.json"
    if not pid_file.exists():
        print(f"{name}: nessun file PID; niente da arrestare")
        return
    procs = json.loads(pid_file.read_text())
    for item in reversed(procs):
        try:
            os.killpg(item["pid"], signal.SIGTERM)
        except ProcessLookupError:
            pass
    deadline = time.time() + 3
    for item in procs:
        while _alive(item["pid"]) and time.time() < deadline:
            time.sleep(0.05)
        if _alive(item["pid"]):
            try: os.killpg(item["pid"], signal.SIGKILL)
            except ProcessLookupError: pass
    pid_file.unlink(missing_ok=True)
    print(f"{name}: server arrestati")

def status(name):
    scenario = ROOT / name
    pid_file = scenario / "run/servers.json"
    if not pid_file.exists():
        print(f"{name}: stopped")
        return
    procs = json.loads(pid_file.read_text())
    for p in procs:
        print(f"{name}: {p['role']} 127.0.0.1:{p['port']} {'up' if _alive(p['pid']) else 'down'}")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("start", "stop", "status"))
    parser.add_argument("scenario", choices=sorted(PROFILES))
    args = parser.parse_args()
    {"start": start, "stop": stop, "status": status}[args.action](args.scenario)

if __name__ == "__main__":
    main()
