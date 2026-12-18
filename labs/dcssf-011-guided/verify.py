#!/usr/bin/env python3
"""HTTP/backend/report end-to-end verifier; prints PASS/FAIL/SKIP and exits nonzero on FAIL."""
import json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
BASE = os.environ.get("DCSSF_BASE_URL", "http://127.0.0.1:32681")
REPORT = ROOT / "run/reports/enterprise_ids_ips"
TOKEN = os.environ.get("DCSSF_LAB_ADMIN_TOKEN", "local-lab-only")
FAILS = 0

def check(label, passed, detail=""):
    global FAILS
    status = 'SKIP' if passed is None else ('PASS' if passed else 'FAIL')
    print(f"{status} {label}" + (f" — {detail}" if detail else ""), flush=True)
    if passed is False: FAILS += 1

def req(url, method="GET", headers=None, body=None, timeout=4):
    data = body.encode() if isinstance(body, str) else body
    q = Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urlopen(q, timeout=timeout) as r: return r.status, r.read().decode(errors="replace")
    except HTTPError as e: return e.code, e.read().decode(errors="replace")
    except (URLError, TimeoutError, OSError) as e: return 0, str(e)

def call(path, tx=None, method="POST", role=None):
    h = {"Content-Type":"application/json"}
    if tx is not None: path += ("&" if "?" in path else "?") + "tx=" + quote(tx, safe="")
    if role is not None: h["X-Lab-Role"] = role
    return req(BASE + path, method, h, "{}" if method == "POST" else None)

def state(port):
    code, body = req(f"http://127.0.0.1:{port}/__lab/state", headers={"X-Lab-Admin":TOKEN})
    return json.loads(body) if code == 200 else {"count":-1,"error":body}

def counts(): return state(32781)["count"], state(32782)["count"]
def wait_report(ids, timeout=5):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        if REPORT.exists():
            text=REPORT.read_text(errors="replace")
            if all(f"QUARANTINED_TX={x}" in text for x in ids): return True, text
        time.sleep(.05)
    return False, REPORT.read_text(errors="replace") if REPORT.exists() else "report absent"

def reset(tx):
    REPORT.unlink(missing_ok=True)
    return call("/flow/reset",tx)

def main():
    global FAILS
    if not BASE.startswith(("http://127.0.0.1:","http://localhost:")):
        print("FAIL refusing non-loopback DCSSF URL"); return 2
    for p in (32781,32782):
        c,_=req(f"http://127.0.0.1:{p}/__lab/state",headers={"X-Lab-Admin":TOKEN})
        if c != 200:
            print(f"FAIL backend service unavailable on {p}"); return 2
    REPORT.parent.mkdir(parents=True,exist_ok=True)
    # Legitimate partial flow: correct first route; incomplete sequence does not quarantine.
    reset("legit-1"); before=counts()
    c,b=call("/flow/start","legit-1"); after=counts()
    check("legitimate start forwards to service-a",c==200 and '"service": "service-a"' in b and after==(before[0]+1,before[1]),f"HTTP {c}, counts {before}->{after}")
    c,_=call("/flow/protected","legit-1"); check("incomplete flow is not quarantined",c==200,f"HTTP {c}")
    # Ordered pair creates report/state; only later request is denied.
    reset("attack-1"); before=counts()
    a=call("/flow/start","attack-1"); b=call("/flow/commit","attack-1"); after=counts()
    check("first and second observations reach distinct services",a[0]==200 and b[0]==200 and after==(before[0]+1,before[1]+1),f"HTTP {a[0]}/{b[0]}, counts {before}->{after}")
    ready,text=wait_report(["attack-1"]); check("IDS correlated transaction REPORT arrives asynchronously",ready)
    c,_=call("/flow/protected","attack-1"); check("subsequent protected request denied",c==403,f"HTTP {c}")
    check("denied request did not reach backend",counts()==after,f"counts {after}->{counts()}")
    c,_=call("/flow/protected","other-1"); check("state is keyed by explicit transaction",c==200,f"HTTP {c}")
    # Two partial instances interleave, then complete independently.
    reset("mix-A"); reset("mix-B"); REPORT.unlink(missing_ok=True)
    sequence=[("/flow/start","mix-A"),("/flow/start","mix-B"),("/flow/commit","mix-A"),("/flow/commit","mix-B")]
    results=[call(path,tx)[0] for path,tx in sequence]
    ready,_=wait_report(["mix-A","mix-B"])
    check("interleaved transactions remain independently correlated",all(x==200 for x in results) and ready,f"HTTP={results}, both reports={ready}")
    ca,_=call("/flow/protected","mix-A"); cb,_=call("/flow/protected","mix-B")
    check("each interleaved transaction has its own mitigation",ca==403 and cb==403,f"A={ca}, B={cb}")
    # Out-of-order second event cannot complete a not-yet-started sequence.
    reset("order-1"); REPORT.unlink(missing_ok=True)
    call("/flow/commit","order-1"); call("/flow/start","order-1")
    c,_=call("/flow/protected","order-1"); check("out-of-order commit does not retroactively complete",c==200,f"HTTP {c}")
    # Duplicate start is tested as an explicit behavior: a later matching commit can complete one pending instance.
    reset("dup-1"); REPORT.unlink(missing_ok=True)
    call("/flow/start","dup-1"); call("/flow/start","dup-1"); call("/flow/commit","dup-1")
    ready,_=wait_report(["dup-1"]); c,_=call("/flow/protected","dup-1")
    check("duplicate start has deterministic documented mitigation",ready and c==403,f"report={ready}, HTTP {c}")
    # Missing and forged identifiers: missing rejected; arbitrary key is not a trusted role.
    before=counts(); c,_=call("/flow/start",None); after=counts()
    check("missing transaction ID rejected before backend",c==400 and after==before,f"HTTP {c}, counts {before}->{after}")
    before=counts(); c,_=call("/flow/protected","forged-admin",role="admin"); after=counts()
    check("forged correlation ID is not a trusted identity (documented bypass)",c==200 and after==(before[0]+1,before[1]),f"HTTP {c}, backend delta={(after[0]-before[0],after[1]-before[1])}")
    # Mismatched keys must not correlate.
    reset("mismatch-A"); REPORT.unlink(missing_ok=True)
    call("/flow/start","mismatch-A"); call("/flow/commit","mismatch-B")
    c,_=call("/flow/protected","mismatch-A"); check("different transaction IDs do not correlate",c==200,f"HTTP {c}")
    # Concurrent identical transitions are observationally qualified, not atomicity claims.
    reset("race-1"); REPORT.unlink(missing_ok=True)
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures=[pool.submit(call,"/flow/start","race-1") for _ in range(4)] + [pool.submit(call,"/flow/commit","race-1") for _ in range(4)]
        concurrent=[f.result()[0] for f in futures]
    check("concurrent requests accepted (outcome race is not atomicity proof)",all(x==200 for x in concurrent),f"HTTP={concurrent}")
    check("concurrent compound-state atomicity",None,"SKIP: DSL shared writes are not a transactional read-modify-write guarantee")
    check("retroactive blocking",None,"SKIP: IDS runs after request observation; only later IPS requests can be denied")
    print(f"SUMMARY fail={FAILS}; runtime execution is for user qualification only")
    return 1 if FAILS else 0

if __name__=="__main__": sys.exit(main())
