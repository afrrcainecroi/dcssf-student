#!/usr/bin/env python3
"""Operator-only unified Docker runtime qualification for isolated ARS fixtures.

This authoring task must not execute this script. It contacts only loopback and
starts/stops only the uniquely named container created by this invocation.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import fcntl
import json
import http.client
import os
from pathlib import Path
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

ROOT=Path(__file__).resolve().parent
IMAGE="francoarcieri/dcssf:07.05"
AUTHORIZED_REUSE_CONTAINER="24d7770ee762"
FIXTURE_BACKEND_ENDPOINT="127.0.0.1:32950" # replaced in the owned temporary fixture
ADMIN="ars-examples-local-admin"
ENV={
 "GUILE_LOAD_PATH":"/new_devs/usr/local/mtfa-guile-libs/share/guile/site/3.0/",
 "GUILE_LOAD_COMPILED_PATH":"/new_devs/usr/local/mtfa-guile-libs/",
 "LD_LIBRARY_PATH":"/new_devs/usr/local/mtfa-guile-libs/lib/:/new_devs/usr/local/shared/lib/",
}

def request(url, method="GET", headers=None, body=None, source_port=None, timeout=4):
    data=body.encode() if isinstance(body,str) else body
    req=urllib.request.Request(url,data=data,headers=headers or {},method=method)
    handlers=[urllib.request.ProxyHandler({})]
    if source_port: handlers.append(SourcePortHandler(source_port))
    opener=urllib.request.build_opener(*handlers)
    try:
        with opener.open(req,timeout=timeout) as response:
            return response.status,response.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        return e.code,e.read().decode(errors="replace")

class SourcePortHandler(urllib.request.HTTPHandler):
    """HTTP handler with a fixed loopback source port for IPSET discrimination."""
    def __init__(self, source_port): super().__init__(); self.source_port=source_port
    def http_open(self, req):
        return self.do_open(lambda host,**kwargs: http.client.HTTPConnection(
            host,source_address=("127.0.0.1",self.source_port),**kwargs),req)

def free_port(port):
    try:
        with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            sock.bind(("127.0.0.1",port))
        return True
    except OSError:
        return False

def report_path(root,name):
    if not name or Path(name).name != name or name in {".",".."}:
        raise ValueError(f"report name must be a basename: {name!r}")
    target=(root/name).resolve()
    if root.resolve() not in target.parents:
        raise ValueError(f"report path escapes owned directory: {name!r}")
    return target

def diagnose_port(port):
    """Best-effort owner report only; never signals or terminates the listener."""
    for command in (["ss","-ltnp",f"sport = :{port}"],["lsof","-nP",f"-iTCP:{port}","-sTCP:LISTEN"]):
        if shutil.which(command[0]):
            try:
                result=subprocess.run(command,capture_output=True,text=True,timeout=2,check=False)
                detail=(result.stdout or result.stderr).strip()
                if detail:return detail[:1000]
            except (OSError,subprocess.TimeoutExpired):pass
    return "owner unavailable (ss/lsof missing or permission denied)"

def owns_container(name,run_id):
    """Only authorize cleanup after the exact run labels prove ownership."""
    try:
        result=subprocess.run(["docker","inspect",name],capture_output=True,text=True,timeout=3,check=True)
        data=json.loads(result.stdout)
        labels=data[0].get("Config",{}).get("Labels",{})
        return (labels.get("dcssf.lab")=="ars-examples" and labels.get("dcssf.run")==run_id
                and data[0].get("State",{}).get("Running") is True)
    except (OSError,subprocess.SubprocessError,ValueError,IndexError,TypeError):
        return False

def inspect_reuse_container(container_id):
    """Verify the one explicitly authorized running container; never create or stop it."""
    if container_id != AUTHORIZED_REUSE_CONTAINER:
        raise RuntimeError(f"reuse mode is restricted to authorized container {AUTHORIZED_REUSE_CONTAINER}")
    result=subprocess.run(["docker","inspect",container_id],capture_output=True,text=True,timeout=5,check=True)
    data=json.loads(result.stdout)
    if len(data)!=1: raise RuntimeError("authorized container lookup was not unique")
    item=data[0]
    if not item.get("Id","").startswith(AUTHORIZED_REUSE_CONTAINER): raise RuntimeError("container ID mismatch")
    if not item.get("State",{}).get("Running"): raise RuntimeError("authorized container is not running")
    if item.get("Config",{}).get("Image")!=IMAGE: raise RuntimeError("authorized container image tag mismatch")
    if not any(m.get("Source")=="/" and m.get("Destination")=="/altro" for m in item.get("Mounts",[])):
        raise RuntimeError("authorized container does not expose host paths at /altro")
    ready=subprocess.run(["docker","exec",container_id,"sh","-lc","test -x /va"],capture_output=True,text=True,timeout=5)
    if ready.returncode: raise RuntimeError("/va is unavailable in the authorized container")
    return item["Id"]

def reused_va_pids(container_id):
    """Return /va PIDs in the existing container; callers must preserve unknown PIDs."""
    result=subprocess.run(["docker","exec",container_id,"sh","-lc","ps -eo pid=,args="],
                          capture_output=True,text=True,timeout=5,check=True)
    pids=[]
    for line in result.stdout.splitlines():
        fields=line.strip().split(None,1)
        if len(fields)==2 and Path(fields[1].split(None,1)[0]).name=="va":
            try:pids.append(int(fields[0]))
            except ValueError:pass
    return pids

def reused_va_alive(container_id,pid,expected_cwd):
    try:
        result=subprocess.run(["docker","exec",container_id,"sh","-lc",
                               f"test -r /proc/{pid}/cmdline && printf '%s\\t' \"$(readlink /proc/{pid}/cwd)\" && tr '\\000' ' ' < /proc/{pid}/cmdline"],
                              capture_output=True,text=True,timeout=3,check=True)
        fields=result.stdout.strip().split("\t",1)
        if len(fields)!=2 or fields[0]!=expected_cwd:return False
        argv=fields[1].split()
        return bool(argv and Path(argv[0]).name=="va")
    except (OSError,subprocess.SubprocessError):return False

def stop_reused_va(container_id,pid,expected_cwd,proc):
    """Stop only the /va process launched by this run, escalating if it ignores signals."""
    if pid is not None and reused_va_alive(container_id,pid,expected_cwd):
        for sig,wait_seconds in (("TERM",3),("KILL",2)):
            subprocess.run(["docker","exec",container_id,"kill",f"-SIG{sig}",str(pid)],
                           stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False,timeout=4)
            deadline=time.monotonic()+wait_seconds
            while time.monotonic()<deadline and reused_va_alive(container_id,pid,expected_cwd):
                time.sleep(.1)
            if not reused_va_alive(container_id,pid,expected_cwd):break
    try:proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        # This terminates only the docker-exec client process after the owned VA cleanup attempt.
        proc.terminate()
        try:proc.wait(timeout=2)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()

def host_path_in_reuse_container(path):
    resolved=Path(path).resolve()
    return "/altro"+str(resolved)

def backend_state(backend_port):
    status,text=request(f"http://127.0.0.1:{backend_port}/__lab/state",headers={"X-Lab-Admin":ADMIN})
    if status!=200: raise RuntimeError(f"backend state HTTP {status}")
    return json.loads(text)

def check_port(port):
    with socket.create_connection(("127.0.0.1",port),timeout=.2): return True

def await_listener(proc,port,timeout=20):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        if proc.poll() is not None: raise RuntimeError(f"VA container exited ({proc.returncode})")
        try:
            with socket.create_connection(("127.0.0.1",port),timeout=.2): return
        except OSError: time.sleep(.1)
    raise TimeoutError(f"VA did not listen on 127.0.0.1:{port}")

def result_record(out,case,status,detail=""):
    record={"id":case["id"],"category":case["category"],"status":status,"detail":detail,
            "catalog_status":case["status"],"runtime_qualified":status=="PASS"}
    print(f"{status} {case['id']} — {detail}".rstrip(),flush=True)
    out.seek(0,os.SEEK_END)
    out.write(json.dumps(record,ensure_ascii=False)+"\n"); out.flush()
    return record

def run_case(case,base_url,run_id,out,report_root,backend_port):
    if case["status"]=="BLOCKED": return result_record(out,case,"BLOCKED",case.get("blocker","semantic oracle pending"))
    if case.get("runtime_mode")=="observe-only":
        observations=[]
        try:
            for step in case.get("steps",[]):
                path=step["path"].format(run=run_id)
                headers={k:v.format(run=run_id) for k,v in step.get("headers",{}).items()}
                before=backend_state(backend_port)["total"] if "backend_delta" in step else None
                body=step.get("body")
                if isinstance(body,str): body=body.format(run=run_id)
                repeat=step.get("parallel",1)
                if repeat>1:
                    with ThreadPoolExecutor(max_workers=min(repeat,16)) as pool:
                        replies=list(pool.map(lambda _: request(base_url+path,step.get("method","GET"),headers,body,step.get("source_port")),range(repeat)))
                    status,reply_body=replies[0]
                    item={"parallel_requests":repeat,"responses":[{"http":code,"body":text[:200]} for code,text in replies]}
                else:
                    status,reply_body=request(base_url+path,step.get("method","GET"),headers,body,step.get("source_port"))
                    item={"http":status,"body":reply_body[:300]}
                if before is not None:item["backend_delta_observed"]=backend_state(backend_port)["total"]-before
                observations.append(item)
                continue
            report=case.get("report")
            if report:
                path=report_path(report_root,report["file"]); marker=report.get("marker","").format(run=run_id)
                deadline=time.monotonic()+report.get("timeout_seconds",5)
                while time.monotonic()<deadline:
                    try:
                        if path.is_file() and marker in path.read_text(errors="replace"):
                            observations.append({"report_file":path.name,"report_excerpt":path.read_text(errors="replace")[:500]});break
                    except OSError:pass
                    time.sleep(.1)
        except Exception as exc:
            observations.append({"probe_error":f"{type(exc).__name__}: {exc}"})
            return result_record(out,case,"BLOCKED","probe was not completed; "+json.dumps(observations))
        return result_record(out,case,"SKIP","probe completed; oracle intentionally unasserted: "+json.dumps(observations))
    try:
        report=case.get("report")
        report_file=report_path(report_root,report["file"]) if report else None
        old_mtime=report_file.stat().st_mtime_ns if report_file and report_file.exists() else 0
        for index,step in enumerate(case.get("steps",[])):
            wait_spec=step.get("wait_report")
            wait_file=report_path(report_root,wait_spec["file"]) if wait_spec else None
            wait_old=wait_file.stat().st_mtime_ns if wait_file and wait_file.exists() else 0
            before=backend_state(backend_port)["total"] if "backend_delta" in step else None
            path=step["path"].format(run=run_id)
            url=base_url+path
            headers={k:v.format(run=run_id) for k,v in step.get("headers",{}).items()}
            body=step.get("body")
            if isinstance(body,str):body=body.format(run=run_id)
            status,body=request(url,step.get("method","GET"),headers,body,step.get("source_port"))
            if status!=step["status"]: return result_record(out,case,"FAIL",f"step {index+1}: HTTP {status}, expected {step['status']}; {body[:160]}")
            if step.get("body_contains") and step["body_contains"] not in body:
                return result_record(out,case,"FAIL",f"step {index+1}: body missing {step['body_contains']!r}")
            if "backend_delta" in step:
                delta=backend_state(backend_port)["total"]-before
                if delta!=step["backend_delta"]:
                    return result_record(out,case,"FAIL",f"step {index+1}: backend delta {delta}, expected {step['backend_delta']}")
            absent_step=step.get("report_absent")
            if absent_step:
                absent_file=report_path(report_root,absent_step["file"])
                absent_marker=absent_step.get("marker","").format(run=run_id)
                deadline=time.monotonic()+absent_step.get("quiet_seconds",.5)
                while time.monotonic()<deadline:
                    try:
                        if absent_file.is_file() and absent_marker in absent_file.read_text(errors="replace"):
                            return result_record(out,case,"FAIL",f"step {index+1}: unexpected report marker {absent_marker!r}")
                    except OSError: pass
                    time.sleep(.05)
            if wait_spec:
                wait_marker=wait_spec.get("marker","").format(run=run_id)
                deadline=time.monotonic()+wait_spec.get("timeout_seconds",5)
                def step_report_fresh():
                    try:return wait_file.is_file() and wait_file.stat().st_mtime_ns>wait_old and wait_marker in wait_file.read_text(errors="replace")
                    except OSError:return False
                while time.monotonic()<deadline and not step_report_fresh():time.sleep(.1)
                if not step_report_fresh():return result_record(out,case,"FAIL",f"step {index+1}: report {wait_file.name} missing fresh marker {wait_marker!r}")
        if report:
            markers=[m.format(run=run_id) for m in report.get("markers",[report.get("marker","")])]
            deadline=time.monotonic()+report.get("timeout_seconds",5)
            def fresh():
                try:
                    if not report_file.is_file() or report_file.stat().st_mtime_ns<=old_mtime:return False
                    content=report_file.read_text(errors="replace")
                    return all(marker in content for marker in markers)
                except OSError:return False
            while time.monotonic()<deadline and not fresh():time.sleep(.1)
            if not fresh(): return result_record(out,case,"FAIL",f"fresh report {report_file.name} missing markers {markers!r}")
        absent=case.get("report_absent")
        if absent:
            marker=absent["marker"].format(run=run_id); path=report_path(report_root,absent["file"])
            deadline=time.monotonic()+absent.get("quiet_seconds",.5)
            while time.monotonic()<deadline:
                try:
                    if path.is_file() and marker in path.read_text(errors="replace"):
                        return result_record(out,case,"FAIL",f"unexpected report marker {marker!r}")
                except OSError: pass
                time.sleep(.05)
        return result_record(out,case,"PASS","HTTP/body/backend/report assertions matched")
    except (OSError,TimeoutError,urllib.error.URLError,ConnectionError) as exc:
        return result_record(out,case,"BLOCKED",f"infrastructure probe error: {type(exc).__name__}: {exc}")
    except Exception as exc:
        return result_record(out,case,"FAIL",f"exception: {type(exc).__name__}: {exc}")

def main():
    def interrupt(signum, frame): raise KeyboardInterrupt(f"signal {signum}")
    signal.signal(signal.SIGTERM, interrupt)
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--category",choices=["ips","set-ip","urlset","dictionary","ids","operators","cooperation"])
    ap.add_argument("--id",dest="example_id")
    ap.add_argument("--list",action="store_true",help="list stable example IDs without starting services")
    ap.add_argument("--reuse-container",metavar="CONTAINER_ID",
                    help=f"run sequential VA fixtures via docker exec in authorized container {AUTHORIZED_REUSE_CONTAINER}; creates no containers")
    args=ap.parse_args()
    catalog=json.loads((ROOT/"catalog.json").read_text())
    cases=catalog["examples"]
    if args.example_id:
        cases=[c for c in cases if c["id"]==args.example_id]
        if not cases: raise SystemExit(f"unknown example ID: {args.example_id}")
    if args.category: cases=[c for c in cases if c["category"]==args.category]
    if args.list:
        for c in cases: print(f"{c['id']}\t{c['category']}\t{c['status']}\t{c['title']}")
        return 0
    if not cases: raise SystemExit("no examples selected")
    reuse_container_id=None
    if args.reuse_container:
        try:
            reuse_container_id=inspect_reuse_container(args.reuse_container)
            active=reused_va_pids(reuse_container_id)
            if active: raise RuntimeError(f"pre-existing VA process(es) detected; refusing to interfere: {active}")
        except (OSError,subprocess.SubprocessError,ValueError,RuntimeError) as exc:
            raise SystemExit(f"reuse-container preflight failed: {type(exc).__name__}: {exc}")
    run_id=uuid.uuid4().hex
    lab_run_dir=ROOT/"run"
    if lab_run_dir.is_symlink(): raise SystemExit("refusing symlink run directory")
    lab_run_dir.mkdir(exist_ok=True)
    if ROOT not in lab_run_dir.resolve().parents: raise SystemExit("run directory escapes laboratory root")
    suite_lock=(lab_run_dir/".suite.lock").open("a+")
    lock_error=""
    try: fcntl.flock(suite_lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError: lock_error="another ars-examples suite invocation owns the laboratory lock"
    run_root=lab_run_dir/run_id; run_root.mkdir(parents=True,exist_ok=False)
    if lab_run_dir.resolve() not in run_root.resolve().parents: raise SystemExit("run output escaped owned run directory")
    records=[]; infrastructure=[]; backend_ports={}; bootstrap_checks={}
    categories=list(dict.fromkeys(c["category"] for c in cases if c["status"]!="BLOCKED"))
    summary_path=run_root/"summary.jsonl"
    summary_json=run_root/"summary.json"; completed_run=False
    def persist(complete=False):
        counts={key:sum(1 for r in records if r["status"]==key) for key in ("PASS","FAIL","SKIP","BLOCKED")}
        aggregate={"run_id":run_id,"image":IMAGE,"complete":complete and completed_run,"counts":counts,
                   "execution_mode":"docker-exec-reuse" if reuse_container_id else "docker-run-isolated",
                   "container_id":reuse_container_id,"infrastructure_errors":infrastructure,"backend_ports":backend_ports,
                   "bootstrap_checks":bootstrap_checks,"results":records}
        tmp=summary_json.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(aggregate,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        tmp.replace(summary_json)
    with summary_path.open("w",encoding="utf-8") as out:
        for c in cases:
            if c["status"]=="BLOCKED": records.append(result_record(out,c,"BLOCKED",c.get("blocker","semantic oracle pending")))
        persist()
        if lock_error:
            infrastructure.append(lock_error)
            for case in cases:
                if case["status"]!="BLOCKED": records.append(result_record(out,case,"BLOCKED",lock_error))
            completed_run=True
            persist(complete=True)
            counts={key:sum(1 for r in records if r["status"]==key) for key in ("PASS","FAIL","SKIP","BLOCKED")}
            print("\nARS examples qualification summary: "+" ".join(f"{k}={v}" for k,v in counts.items()),flush=True)
            print(f"Machine-readable results: {summary_json}",flush=True)
            return 2
        if shutil.which("docker") is None:
            message="Docker CLI unavailable; no category was started"
            infrastructure.append(message)
            for case in cases:
                if case["status"]!="BLOCKED": records.append(result_record(out,case,"BLOCKED",message))
            completed_run=True
            persist(complete=True)
            counts={key:sum(1 for r in records if r["status"]==key) for key in ("PASS","FAIL","SKIP","BLOCKED")}
            print("\nARS examples qualification summary: "+" ".join(f"{k}={v}" for k,v in counts.items()),flush=True)
            print(f"Machine-readable results: {summary_json}",flush=True)
            return 2
        try:
            for category in categories:
                selected=[c for c in cases if c["category"]==category and c["status"]!="BLOCKED"]
                spec=catalog["categories"][category]; va_port=spec["va_port"]
                support_ports={spec[k] for k in ("va_port","control_port","hw_agent_port","sw_agent_port","trace_port","kam_port")}
                if len(support_ports)!=6:
                    message=f"duplicate listener port in category profile {category}"
                    infrastructure.append(message)
                    for case in selected: records.append(result_record(out,case,"BLOCKED",message))
                    persist(); continue
                conflicts=[port for port in sorted(support_ports) if not free_port(port)]
                if conflicts:
                    diagnostics={str(port):diagnose_port(port) for port in conflicts}
                    message=f"category {category} loopback port conflict(s): {diagnostics}"
                    infrastructure.append(message)
                    for case in selected: records.append(result_record(out,case,"BLOCKED",message))
                    persist(); continue
                run_group=run_root/category; run_group.mkdir()
                fixture_root=run_group/"fixture"; fixture_root.mkdir()
                fixture=fixture_root/category; fixture.mkdir()
                shutil.copy2(ROOT/"empty.scm",fixture_root/"empty.scm")
                conf=(ROOT/category/"examples.conf").read_text(encoding="utf-8")
                (fixture/"examples.conf").write_text(conf,encoding="utf-8")
                report_root=fixture/"run"/"reports"; report_root.mkdir(parents=True)
                if report_root.is_symlink() or fixture_root.resolve() not in report_root.resolve().parents:
                    raise RuntimeError("refusing report path outside owned fixture directory")
                ars=(ROOT/category/"examples.ars").read_text(encoding="utf-8")
                va_log=(run_group/"va.log").open("w")
                backend_log=(run_group/"backend.log").open("w")
                va=None; va_pid=None; backend=None; reservation=None
                container=f"dcssf-ars-examples-{run_id}-{category}"
                guest_workdir=None
                try:
                    reservation=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
                    reservation.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
                    reservation.bind(("127.0.0.1",0)); reservation.listen(16)
                    backend_port=reservation.getsockname()[1]
                    backend_ports[category]=backend_port
                    block_path=f"/__lab/bootstrap/{run_id}/policy"
                    forward_path=f"/__lab/bootstrap/{run_id}/forward"
                    canary=(f'\nDEFINE IPS "runner_policy_canary_{category}"\n'
                            f'    CONDITION http.url is "{block_path}"\n'
                            f'    ACTION ANSWER 418 "ARS-EXAMPLES-POLICY-LOADED"\n;\n'
                            f'DEFINE IPS "runner_forward_canary_{category}"\n'
                            f'    CONDITION http.url is "{forward_path}"\n'
                            f'    ACTION tcp.redirect "127.0.0.1:{backend_port}"\n;\n')
                    (fixture/"examples.ars").write_text(ars.replace(FIXTURE_BACKEND_ENDPOINT,f"127.0.0.1:{backend_port}")+canary,encoding="utf-8")
                    env=os.environ.copy(); env["DCSSF_LAB_ADMIN_TOKEN"]=ADMIN
                    backend=subprocess.Popen([sys.executable,str(ROOT/"backend.py"),"--listen-fd",str(reservation.fileno())],
                                             stdout=backend_log,stderr=subprocess.STDOUT,env=env,pass_fds=(reservation.fileno(),))
                    reservation.close(); reservation=None
                    deadline=time.monotonic()+5
                    while time.monotonic()<deadline:
                        if backend.poll() is not None: raise RuntimeError(f"owned backend exited ({backend.returncode}); see {run_group/'backend.log'}")
                        try:
                            backend_state(backend_port); break
                        except Exception: time.sleep(.05)
                    else: raise TimeoutError(f"owned backend readiness timeout on 127.0.0.1:{backend_port}")
                    bootstrap_checks[category]={"backend_direct_readiness":"PASS"}
                    persist()
                    if reuse_container_id:
                        if reused_va_pids(reuse_container_id):
                            raise RuntimeError("a VA process appeared after preflight; refusing to interfere")
                        guest_root=host_path_in_reuse_container(fixture_root)
                        guest_workdir=f"{guest_root}/{category}"
                        for item in (f"{guest_workdir}/examples.conf",f"{guest_workdir}/examples.ars",
                                     f"{guest_root}/empty.scm",f"{guest_workdir}/run/reports"):
                            check=subprocess.run(["docker","exec",reuse_container_id,"test","-r",item],
                                                 capture_output=True,text=True,timeout=5)
                            if check.returncode: raise RuntimeError(f"fixture is not readable in authorized container: {item}")
                        writable=subprocess.run(["docker","exec",reuse_container_id,"test","-w",f"{guest_workdir}/run/reports"],
                                                capture_output=True,text=True,timeout=5)
                        if writable.returncode: raise RuntimeError("temporary fixture report directory is not writable")
                        cmd=["docker","exec","--workdir",guest_workdir,"--env","GUILE_AUTO_COMPILE=0"]
                        for key,value in ENV.items():cmd += ["--env",f"{key}={value}"]
                        cmd += [reuse_container_id,"/va","examples.conf"]
                    else:
                        cmd=["docker","run","--rm","--name",container,"--label","dcssf.lab=ars-examples","--label",f"dcssf.run={run_id}","--net","host",
                             "--mount",f"type=bind,src={fixture_root},dst=/lab,readonly",
                             "--mount",f"type=bind,src={report_root},dst=/lab/{category}/run/reports",
                             "--workdir",f"/lab/{category}"]
                        for key,value in ENV.items(): cmd += ["--env",f"{key}={value}"]
                        cmd += ["--entrypoint","/va",IMAGE,"examples.conf"]
                    va=subprocess.Popen(cmd,stdout=va_log,stderr=subprocess.STDOUT)
                    await_listener(va,va_port)
                    if reuse_container_id:
                        pids=reused_va_pids(reuse_container_id)
                        if len(pids)!=1 or not reused_va_alive(reuse_container_id,pids[0],guest_workdir):
                            raise RuntimeError(f"frontend listener is not backed by this run's VA process: {pids}")
                        va_pid=pids[0]
                        bootstrap_checks[category]["authorized_container_reused"]=reuse_container_id
                        bootstrap_checks[category]["no_new_container_created"]="PASS"
                    elif not owns_container(container,run_id):
                        raise RuntimeError("frontend listener is not backed by this run's running VA container")
                    bootstrap_checks[category]["va_container_running"]="PASS"
                    bootstrap_checks[category]["frontend_listener"]="PASS"
                    base_url=f"http://127.0.0.1:{va_port}"
                    before=backend_state(backend_port)["total"]
                    canary_status,canary_body=request(base_url+block_path)
                    after=backend_state(backend_port)["total"]
                    if canary_status!=418 or "ARS-EXAMPLES-POLICY-LOADED" not in canary_body or after-before!=0:
                        raise RuntimeError(f"policy canary failed: HTTP {canary_status}, backend delta {after-before}, body={canary_body[:160]!r}")
                    bootstrap_checks[category]["policy_loaded_and_inline_ips_applied"]="PASS"
                    forward_before=backend_state(backend_port)["total"]
                    forward_status,forward_body=request(base_url+forward_path)
                    forward_after=backend_state(backend_port)["total"]
                    if forward_status!=200 or "ars-examples" not in forward_body or forward_after-forward_before!=1:
                        raise RuntimeError(f"forwarding canary failed: HTTP {forward_status}, backend delta {forward_after-forward_before}, body={forward_body[:160]!r}")
                    bootstrap_checks[category]["forwarding_to_backend"]="PASS"
                    reset_status,reset_body=request(f"http://127.0.0.1:{backend_port}/__lab/reset",headers={"X-Lab-Admin":ADMIN})
                    if reset_status!=200 or '"reset":true' not in reset_body: raise RuntimeError("could not reset backend counters after forwarding canary")
                    bootstrap_checks[category]["backend_counter_reset"]="PASS"
                    persist()
                    with (run_group/"summary.jsonl").open("a",encoding="utf-8") as caseout:
                        for case in selected:
                            record=run_case(case,base_url,run_id,caseout,report_root,backend_port)
                            records.append(record)
                            if record["status"]=="BLOCKED": infrastructure.append(f"{case['id']}: {record['detail']}")
                            persist()
                except Exception as exc:
                    message=f"category {category} bootstrap/infrastructure: {type(exc).__name__}: {exc}"
                    infrastructure.append(message)
                    bootstrap_checks.setdefault(category,{})["error"]=message
                    completed={r["id"] for r in records}
                    for case in selected:
                        if case["id"] not in completed:
                            records.append(result_record(out,case,"BLOCKED",message))
                            persist()
                finally:
                    if reservation is not None: reservation.close()
                    if va is not None:
                        if reuse_container_id:
                            try:stop_reused_va(reuse_container_id,va_pid,guest_workdir,va)
                            except Exception as exc:
                                infrastructure.append(f"authorized VA cleanup error ({va_pid}): {type(exc).__name__}: {exc}")
                        else:
                            if va.poll() is None:
                                if owns_container(container,run_id):
                                    subprocess.run(["docker","stop","--time","5",container],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False)
                                else:
                                    infrastructure.append(f"container cleanup skipped: ownership labels unavailable for {container}")
                            try: va.wait(timeout=8)
                            except subprocess.TimeoutExpired:
                                va.terminate()
                                try: va.wait(timeout=2)
                                except subprocess.TimeoutExpired: va.kill(); va.wait()
                    if backend is not None and backend.poll() is None:
                        backend.terminate()
                        try: backend.wait(timeout=3)
                        except subprocess.TimeoutExpired: backend.kill(); backend.wait()
                    va_log.close(); backend_log.close()
                    persist()
        except KeyboardInterrupt:
            infrastructure.append("operator interruption; completed records retained")
            persist()
            raise
        finally:
            persist()
    completed_run=True
    persist(complete=True)
    counts={key:sum(1 for r in records if r["status"]==key) for key in ("PASS","FAIL","SKIP","BLOCKED")}
    print("\nARS examples qualification summary: "+" ".join(f"{k}={v}" for k,v in counts.items()),flush=True)
    print(f"Machine-readable results: {summary_json}",flush=True)
    if counts["FAIL"]: return 1
    if infrastructure or counts["BLOCKED"]: return 2
    return 0

if __name__=="__main__": raise SystemExit(main())
