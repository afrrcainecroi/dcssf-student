#!/usr/bin/env python3
"""User-run verifier for synthetic ARS dictionary correlation; not an auth test."""
import os
from pathlib import Path
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
BASE = os.environ.get("DCSSF_BASE_URL", "http://127.0.0.1:33281")
REPORTS = ROOT / "run/reports"
FAILURES = []
BLOCKED = []


def result(name, passed, detail=""):
    state = "PASS" if passed else "FAIL"
    print(f"{state} {name}" + (f" — {detail}" if detail else ""), flush=True)
    if not passed:
        FAILURES.append(name)


def request(path, timeout=5):
    try:
        req = Request(BASE + path, headers={"Connection": "close"})
        with urlopen(req, timeout=timeout) as response:
            return response.status, response.read().decode("utf-8", errors="replace")
    except HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", errors="replace")
    except (URLError, TimeoutError, OSError) as exc:
        return 0, str(exc)


def stamp(name):
    try:
        st = (REPORTS / name).stat()
        return st.st_mtime_ns, st.st_size
    except OSError:
        return None


def wait_report(name, marker, old_stamp, timeout=5):
    deadline = time.monotonic() + timeout
    path = REPORTS / name
    while time.monotonic() < deadline:
        try:
            if stamp(name) != old_stamp and marker in path.read_text(errors="replace"):
                return True
        except OSError:
            pass
        time.sleep(0.05)
    return False


def trigger_sequence(first, second, report, marker, backend_label="A"):
    old_stamp = stamp(report)
    first_status, first_body = request(first)
    second_status, second_body = request(second)
    found = wait_report(report, marker, old_stamp)
    backend_seen = all(f"LAB_BACKEND={backend_label}" in body
                       for body in (first_body, second_body))
    return first_status == 200 and second_status == 200 and backend_seen and found, (
        f"HTTP=({first_status},{second_status}), backend={backend_seen}, report={found}")


def no_report_sequence(first, second, report, marker, backend_label="A", quiet=1.5):
    path = REPORTS / report
    try:
        path.unlink()
    except FileNotFoundError:
        pass
    first_status, first_body = request(first)
    second_status, second_body = request(second)
    backend_seen = all(f"LAB_BACKEND={backend_label}" in body
                       for body in (first_body, second_body))
    deadline = time.monotonic() + quiet
    found = False
    while time.monotonic() < deadline:
        try:
            if path.exists() and marker in path.read_text(errors="replace"):
                found = True
                break
        except OSError:
            pass
        time.sleep(0.05)
    return first_status == 200 and second_status == 200 and backend_seen and not found, (
        f"HTTP=({first_status},{second_status}), backend={backend_seen}, unexpected report={found}")


def main():
    if not BASE.startswith(("http://127.0.0.1:", "http://localhost:")):
        print("FAIL refusing non-loopback DCSSF_BASE_URL")
        return 2
    REPORTS.mkdir(parents=True, exist_ok=True)

    ok, detail = trigger_sequence("/ti008/a/start", "/ti008/a/confirm",
                                  "ti008_synthetic_a", "TI008_SYNTHETIC_A_CORRELATED")
    result("synthetic positive A dictionary + NEXT correlation", ok, detail)

    cases = [
        ("asset B non-applicable", "/ti008/b/start", "/ti008/b/confirm",
         "ti008_unexpected_b", "TI008_UNEXPECTED_B_MATCH", "B"),
        ("KEV key missing", "/ti008/negative-kev/start", "/ti008/negative-kev/confirm",
         "ti008_unexpected_missing_kev", "TI008_UNEXPECTED_MISSING_KEV", "A"),
        ("inventory key missing", "/ti008/unknown-inventory/start", "/ti008/unknown-inventory/confirm",
         "ti008_unexpected_unknown_inventory", "TI008_UNEXPECTED_UNKNOWN_INVENTORY", "A"),
        ("different CVE", "/ti008/other-cve/start", "/ti008/other-cve/confirm",
         "ti008_unexpected_other_cve", "TI008_UNEXPECTED_OTHER_CVE", "A"),
    ]
    for label, first, second, report, marker, backend_label in cases:
        ok, detail = no_report_sequence(first, second, report, marker, backend_label)
        result(label, ok, detail)

    # No HTTP request represents the no-event case. No mitigation IPS exists in
    # this blocked prototype, so a client-controlled marker cannot enable one.
    BLOCKED.append("no-event assertion is structural; runtime mitigation is absent")

    spoof_report_names = (
        "ti008_synthetic_a", "ti008_unexpected_b",
        "ti008_unexpected_missing_kev", "ti008_unexpected_unknown_inventory",
        "ti008_unexpected_other_cve",
    )
    before = {name: stamp(name) for name in spoof_report_names}
    status, _ = request(
        "/ti008/spoof?asset=lab-log4j-vulnerable-01&cve=CVE-2021-44228")
    time.sleep(0.5)
    unchanged = all(stamp(name) == old for name, old in before.items())
    result("spoof query does not create correlation report",
           status == 200 and unchanged,
           f"HTTP={status}, report files unchanged={unchanged}")
    BLOCKED.append("authenticated asset identity / no unauthorized mitigation")

    status, body = request("/ti008/first-wins")
    result("first-match-wins sentinel",
           status == 418 and "TI008_FIRST" in body,
           f"HTTP={status}, body={body[:80]!r}")

    BLOCKED.extend([
        "rollback of IPS containment state (no containment action is configured)",
        "request-vs-ENABLE/DISABLE concurrency (no IPS toggle is configured)",
        "undefined-value/runtime lookup error behavior",
        "event absence as a security assertion",
    ])
    for item in BLOCKED:
        print(f"BLOCKED {item}")

    if FAILURES:
        print("RUNTIME NOT QUALIFIED: one or more synthetic reporting assertions failed.")
        return 1
    print("SYNTHETIC REPORT SLICE PASS; TI MITIGATION REMAINS BLOCKED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
