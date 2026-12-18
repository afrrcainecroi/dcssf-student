#!/usr/bin/env python3
"""Manual runtime verifier for the DCSSF-TI-007 atomic IPS/IDS fixture."""
import concurrent.futures
import json
import os
from pathlib import Path
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
BASE = os.environ.get("DCSSF_BASE_URL", "http://127.0.0.1:32981")
ADMIN = "http://127.0.0.1:32983"
OLD_BACKEND = "http://127.0.0.1:32991"
REPORTS = ROOT / "run/reports"
BACKEND_STATE = ROOT / "run/backends"
FAILURES = []


def check(name, passed, detail=""):
    state = "PASS" if passed else "FAIL"
    print(f"{state} {name}" + (f" — {detail}" if detail else ""), flush=True)
    if not passed:
        FAILURES.append(name)


def request(url, method="GET", headers=None, timeout=8):
    req = Request(url, method=method, headers=headers or {})
    try:
        with urlopen(req, timeout=timeout) as response:
            return response.status, response.read().decode(errors="replace")
    except HTTPError as error:
        return error.code, error.read().decode(errors="replace")
    except (URLError, TimeoutError, OSError) as error:
        return 0, str(error)


def call(path, timeout=8):
    return request(BASE + path, timeout=timeout)


def report_stamp(name):
    path = REPORTS / name
    try:
        stat = path.stat()
        return stat.st_mtime_ns, stat.st_size
    except OSError:
        return None


def wait_marker(name, marker, old_stamp=None, timeout=5):
    path = REPORTS / name
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if (path.is_file() and report_stamp(name) != old_stamp
                    and marker in path.read_text(errors="replace")):
                return True
        except OSError:
            pass
        time.sleep(0.05)
    return False


def trigger(path, report, marker):
    old_stamp = report_stamp(report)
    status, body = call(path)
    barrier = wait_marker(report, marker, old_stamp)
    return status == 200 and "TRIGGERED" in body and barrier, f"HTTP={status}, IDS report={barrier}"


def ips_names():
    status, body = request(ADMIN + "/?CMD=ips-list")
    try:
        payload = json.loads(body)
        names = payload.get("names")
        if isinstance(names, list) and all(isinstance(item, str) for item in names):
            return status, set(names), body
    except (ValueError, AttributeError):
        pass
    return status, None, body


def main():
    if not BASE.startswith(("http://127.0.0.1:", "http://localhost:")):
        print("FAIL refusing non-loopback DCSSF_BASE_URL")
        return 2
    REPORTS.mkdir(parents=True, exist_ok=True)
    BACKEND_STATE.mkdir(parents=True, exist_ok=True)
    expected_reports = {
        "atomic_enable": "ATOMIC_ENABLE_DONE",
        "atomic_disable": "ATOMIC_DISABLE_DONE",
        "atomic_setvar": "ATOMIC_SETVAR_DONE",
        "atomic_snapshot_set": "ATOMIC_SNAPSHOT_SET_DONE",
        "atomic_unknown_enable": "ATOMIC_UNKNOWN_ENABLE_DONE",
        "atomic_unknown_disable": "ATOMIC_UNKNOWN_DISABLE_DONE",
    }
    for name in expected_reports:
        try:
            (REPORTS / name).unlink(missing_ok=True)
        except OSError as error:
            print(f"FAIL cannot clear report {name}: {error}")
            return 2

    # Confirm the target service and both backend roles before changing state.
    status, body = request(OLD_BACKEND + "/atomic/route?tag=preflight")
    check("OLD backend reachable", status == 200 and body == "ROUTE_OLD:preflight", f"HTTP={status}, body={body}")
    status, body = request("http://127.0.0.1:32992/atomic/route?tag=preflight")
    check("NEW backend reachable", status == 200 and body == "ROUTE_NEW:preflight", f"HTTP={status}, body={body}")
    if any(name == "OLD backend reachable" or name == "NEW backend reachable" for name in FAILURES):
        return 2

    # ENABLE/DISABLE: each trigger report is a barrier after its IDS action.
    ok, detail = trigger("/atomic/disable", "atomic_disable", "ATOMIC_DISABLE_DONE")
    check("DISABLE_AR action completed", ok, detail)
    status, body = call("/atomic/gate")
    check("disabled IPS falls through", status == 200 and body == "ATOMIC_GATE_FALLTHROUGH", f"HTTP={status}, body={body}")

    ok, detail = trigger("/atomic/enable", "atomic_enable", "ATOMIC_ENABLE_DONE")
    check("ENABLE_AR action completed", ok, detail)
    status, body = call("/atomic/gate")
    check("enabled IPS takes effect on later request", status == 403 and body == "ATOMIC_GATE_ACTIVE", f"HTTP={status}, body={body}")

    ok, detail = trigger("/atomic/disable", "atomic_disable", "ATOMIC_DISABLE_DONE")
    check("DISABLE_AR restores fallthrough", ok, detail)
    status, body = call("/atomic/gate")
    check("disabled gate remains bypassed", status == 200 and body == "ATOMIC_GATE_FALLTHROUGH", f"HTTP={status}, body={body}")

    # SET_VAR_OF_AR: default value, IDS write, then the IPS consumes the copied value.
    status, body = call("/atomic/var")
    check("IPS variable default is OLD", status == 200 and body == "OLD", f"HTTP={status}, body={body}")
    ok, detail = trigger("/atomic/set-var?value=NEW", "atomic_setvar", "ATOMIC_SETVAR_DONE")
    check("SET_VAR_OF_AR completed", ok, detail)
    status, body = call("/atomic/var")
    check("IPS observes IDS-updated variable", status == 200 and body == "NEW", f"HTTP={status}, body={body}")

    # Snapshot: the request reaches OLD backend and is held there after IPS chose
    # its route. IDS changes the rule variable while that request is in flight.
    entered = BACKEND_STATE / "old-snapshot-request-entered"
    entered.unlink(missing_ok=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(call, "/atomic/snapshot", 35)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and not entered.exists():
            time.sleep(0.05)
        check("snapshot request reached OLD backend before update", entered.exists())
        if entered.exists():
            target = quote("127.0.0.1:32992", safe="")
            ok, detail = trigger(
                f"/atomic/snapshot/set?value={target}",
                "atomic_snapshot_set", "ATOMIC_SNAPSHOT_SET_DONE")
            check("snapshot route variable changed while prior request is in flight", ok, detail)
        release_status, release_body = request(
            OLD_BACKEND + "/__lab/release-old", method="POST",
            headers={"X-Lab-Admin": "atomic-lab-local-only"})
        check("release held OLD backend request", release_status == 200 and release_body == "RELEASED",
              f"HTTP={release_status}, body={release_body}")
        old_status, old_body = pending.result(timeout=40)
        check("in-flight request completes using selected OLD route",
              old_status == 200 and old_body == "SNAPSHOT_OLD",
              f"HTTP={old_status}, body={old_body}")
    status, body = call("/atomic/snapshot")
    check("later request uses updated NEW route", status == 200 and body == "SNAPSHOT_NEW",
          f"HTTP={status}, body={body}")

    # Unknown target actions must not create an unordered IPS map entry.
    before_status, before, before_body = ips_names()
    check("IPS list available before unknown-name action", before is not None,
          f"HTTP={before_status}, body={before_body}")
    if before is not None:
        for path, report, marker in (
            ("/atomic/unknown/enable", "atomic_unknown_enable", "ATOMIC_UNKNOWN_ENABLE_DONE"),
            ("/atomic/unknown/disable", "atomic_unknown_disable", "ATOMIC_UNKNOWN_DISABLE_DONE"),
        ):
            ok, detail = trigger(path, report, marker)
            check(f"unknown target action completed as no-op: {path}", ok, detail)
        after_status, after, after_body = ips_names()
        check("unknown IPS name was not inserted", after is not None and after == before
              and "ATOMIC-NO-SUCH-IPS" not in after,
              f"HTTP={after_status}, before={len(before)}, after={len(after) if after is not None else 'invalid'}, body={after_body}")

    # First-match and routing invariants.
    status, body = call("/atomic/first")
    check("first-match-wins preserved", status == 418 and body == "ATOMIC_FIRST", f"HTTP={status}, body={body}")
    status, body = call("/atomic/route?tag=single")
    check("fixed route reaches expected backend", status == 200 and body == "ROUTE_OLD:single", f"HTTP={status}, body={body}")
    tags = [f"client-{index}" for index in range(24)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(lambda tag: call(f"/atomic/route?tag={tag}"), tags))
    check("concurrent requests keep response data isolated",
          all(status == 200 and body == f"ROUTE_OLD:{tag}"
              for tag, (status, body) in zip(tags, results)),
          f"responses={len(results)}, invalid={sum(not (s == 200 and b == f'ROUTE_OLD:{tag}') for tag, (s,b) in zip(tags,results))}")

    # Stress interleaves flag flips, variable writes, and independent HTTP reads.
    def stress_task(index):
        if index % 3 == 0:
            return call("/atomic/enable" if index % 2 else "/atomic/disable")
        if index % 3 == 1:
            value = "OLD" if index % 2 else "NEW"
            return call(f"/atomic/set-var?value={value}")
        if index % 2:
            return call("/atomic/gate")
        return call("/atomic/var")

    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
        outcomes = list(pool.map(stress_task, range(96)))
    accepted = True
    for index, (status, body) in enumerate(outcomes):
        if index % 3 == 0:
            expected_body = "ENABLE_TRIGGERED" if index % 2 else "DISABLE_TRIGGERED"
            accepted &= status == 200 and body == expected_body
        elif index % 3 == 1:
            accepted &= status == 200 and body == "SETVAR_TRIGGERED"
        elif index % 2:
            accepted &= (status, body) in ((200, "ATOMIC_GATE_FALLTHROUGH"), (403, "ATOMIC_GATE_ACTIVE"))
        else:
            accepted &= status == 200 and body in ("OLD", "NEW")
    check("concurrent mixed traffic has only coherent IPS outcomes", accepted,
          "no global request/IDS order is assumed")

    # Restore a known state after asynchronous stress and verify its report barrier.
    ok, detail = trigger("/atomic/enable", "atomic_enable", "ATOMIC_ENABLE_DONE")
    check("final enable action completed", ok, detail)
    ok, detail = trigger("/atomic/set-var?value=NEW", "atomic_setvar", "ATOMIC_SETVAR_DONE")
    check("final variable write completed", ok, detail)
    status, body = call("/atomic/gate")
    check("final gate state is enabled", status == 403 and body == "ATOMIC_GATE_ACTIVE", f"HTTP={status}, body={body}")
    status, body = call("/atomic/var")
    check("final variable state is NEW", status == 200 and body == "NEW", f"HTTP={status}, body={body}")

    print(f"SUMMARY fail={len(FAILURES)}; this verifier has not been run by Codex")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
