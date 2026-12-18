#!/usr/bin/env python3
"""Prepared local HTTP/runtime qualification; intentionally not run while authoring docs."""
import argparse, json, os, time
from urllib.parse import urlencode
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
ROOT=Path(__file__).resolve().parents[1]
PROFILES=json.loads((ROOT/'tools/profiles.json').read_text())

def request(url, method='GET', headers=None, body=None, timeout=4):
    req=Request(url, data=body.encode() if isinstance(body,str) else body, headers=headers or {}, method=method)
    try:
        with urlopen(req, timeout=timeout) as r: return r.status, r.read().decode(errors='replace')
    except HTTPError as e: return e.code, e.read().decode(errors='replace')

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('scenario',choices=sorted(PROFILES)); ap.add_argument('--base-url'); a=ap.parse_args()
    p=PROFILES[a.scenario]; base=a.base_url or f"http://127.0.0.1:{p['va_port']}"
    if not base.startswith(('http://127.0.0.1:', 'http://localhost:')): raise SystemExit('Refusing non-loopback DCSSF URL')
    token=os.environ.get('DCSSF_LAB_ADMIN_TOKEN','local-lab-only'); failures=[]
    def check(label, condition, detail=''):
        print(('PASS' if condition else 'FAIL')+' '+label+(' — '+detail if detail else ''))
        if not condition: failures.append(label)
    def states():
        found={}
        for svc in p['services']:
            status,text=request(f"http://127.0.0.1:{svc['port']}/__lab/state",headers={'X-Lab-Admin':token})
            if status==200: found[svc['role']]=json.loads(text)
        return found
    def reset():
        for svc in p['services']: request(f"http://127.0.0.1:{svc['port']}/__lab/reset",'POST',{'X-Lab-Admin':token})
    if a.scenario=='cybersecurity':
        for case in p['tests']:
            reset(); h=dict(case.get('headers',{})); h['Host']='lab.local'
            status,_=request(base+case['path'],case['method'],h,case.get('body'))
            seen=sum(x['count'] for x in states().values())
            ok=status==case['status'] and ((seen==0) if case.get('blocked') else (seen>0))
            check(case['name'],ok,f'HTTP {status}, backend requests {seen}')
    else:
        # Interleave observations across two explicit correlation IDs, phase by phase.
        w=p["workflow"]; reset(); headers=dict(w["headers"]); headers['Content-Type']='application/json'
        report_root=ROOT/a.scenario/'run/reports'
        def report_stamp(path):
            try: return path.stat().st_mtime_ns if path.is_file() else 0
            except OSError: return 0
        initial_report_stamps={f:report_stamp(f) for f in report_root.glob('*') if f.is_file()} if report_root.exists() else {}
        run_id=f"doc002-{time.time_ns()}"
        tx_key=w.get('transaction_query')
        ids=[f'{run_id}-A',f'{run_id}-B'] if tx_key else ['doc002-A','doc002-B']
        def workflow_url(path,corr):
            if not tx_key: return base+path
            separator='&' if '?' in path else '?'
            return base+path+separator+urlencode({tx_key:corr})
        def report_has(path, marker):
            try: return path.is_file() and marker in path.read_text(errors='replace')
            except OSError: return False
        def fresh_report_has(path, marker):
            return report_stamp(path)>initial_report_stamps.get(path,0) and report_has(path,marker)
        phase_lists=[list(w['phases']) for _ in ids]
        for phase_index in range(max(map(len,phase_lists))):
            for corr, phases in zip(ids,phase_lists):
                if phase_index>=len(phases): continue
                phase=phases[phase_index]; h={**headers,'X-Correlation-ID':corr}
                before_states=states()
                st,_=request(workflow_url(phase['path'],corr),'POST',h,'{}')
                after_states=states(); role=phase['role']
                target_delta=after_states.get(role,{}).get('count',0)-before_states.get(role,{}).get('count',0)
                other_delta=sum(after_states.get(svc['role'],{}).get('count',0)-before_states.get(svc['role'],{}).get('count',0) for svc in p['services'] if svc['role']!=role)
                check(f"{corr} {phase['path']}",st==200 and target_delta==1 and other_delta==0,f'HTTP {st}, {role} +{target_delta}, other backends +{other_delta}')
            if phase_index==0:
                for group in w.get('parallel_groups',[]):
                    # Interleave the AND leaves between transactions; reverse B's order.
                    for branch_index in range(len(group)):
                        for branch_corr in ids:
                            branches=list(group) if branch_corr==ids[0] else list(reversed(group))
                            path=branches[branch_index]; branch_headers={**headers,'X-Correlation-ID':branch_corr}
                            before_states=states(); st,_=request(workflow_url(path,branch_corr),'POST',branch_headers,'{}'); after_states=states()
                            role=w.get('parallel_roles',{}).get(path)
                            if role:
                                delta=after_states.get(role,{}).get('count',0)-before_states.get(role,{}).get('count',0)
                                other=sum(after_states.get(svc['role'],{}).get('count',0)-before_states.get(svc['role'],{}).get('count',0) for svc in p['services'] if svc['role']!=role)
                                check(f'{branch_corr} {path}',st==200 and delta==1 and other==0,f'HTTP {st}, {role} +{delta}, other backends +{other}')
                            else:
                                check(f'{branch_corr} {path}',st==200,f'HTTP {st}')
        outcomes=w.get('outcomes',[])
        for index,corr in enumerate(ids):
            if not outcomes: continue
            selected=outcomes[index % len(outcomes)]
            role=w.get('outcome_roles',[])
            before_states=states() if role else {}
            st,_=request(workflow_url(selected,corr),'POST',{**headers,'X-Correlation-ID':corr},'{}')
            if role:
                expected_role=role[index % len(role)]; after_states=states()
                target_delta=after_states.get(expected_role,{}).get('count',0)-before_states.get(expected_role,{}).get('count',0)
                other_delta=sum(after_states.get(svc['role'],{}).get('count',0)-before_states.get(svc['role'],{}).get('count',0) for svc in p['services'] if svc['role']!=expected_role)
                check(f'{corr} {selected}',st==200 and target_delta==1 and other_delta==0,f'HTTP {st}, {expected_role} +{target_delta}, other backends +{other_delta}')
            else:
                check(f'{corr} {selected}',st==200,f'HTTP {st}')
        # Missing identity/auth must be rejected before any application receives it.
        phase=w['phases'][0]; before=sum(x['count'] for x in states().values())
        st,_=request(workflow_url(phase['path'],f'{run_id}-missing-header'),'POST',headers,'{}'); after=sum(x['count'] for x in states().values())
        check('missing correlation ID denied before backend',st==400 and before==after,f'HTTP {st}, backend delta {after-before}')
        noauth={'X-Correlation-ID':'doc002-noauth'}; before=after
        st,_=request(workflow_url(phase['path'],f'{run_id}-noauth'),'POST',noauth,'{}'); after=sum(x['count'] for x in states().values())
        check('missing authorization denied before backend',st==403 and before==after,f'HTTP {st}, backend delta {after-before}')
        # Optional high-value abuse cases are scoped per profile and check upstream effects.
        object_case=p.get('object_access')
        if object_case:
            total=lambda:sum(x['count'] for x in states().values())
            h=dict(object_case['authorization']); h['Host']='lab.local'
            before=total(); url=base+object_case['path']+'?'+urlencode({object_case['query']:object_case['allowed']})
            st,_=request(url,'GET',h); after=total()
            check('synthetic allowlisted record reaches records service',st==200 and after==before+1,f'HTTP {st}, backend delta {after-before}')
            before=after; url=base+object_case['path']+'?'+urlencode({object_case['query']:object_case['denied']})
            st,_=request(url,'GET',h); after=total()
            check('record enumeration ID rejected before backend',st==404 and after==before,f'HTTP {st}, backend delta {after-before}')
            h.pop('X-Lab-Authorization',None); before=after
            st,_=request(base+object_case['path']+'?'+urlencode({object_case['query']:object_case['allowed']}),'GET',h); after=total()
            check('record request without demo authorization rejected',st==403 and after==before,f'HTTP {st}, backend delta {after-before}')
        replay=p.get('replay')
        if replay:
            total=lambda:sum(x['count'] for x in states().values())
            headers={**replay['authorization'],'X-Correlation-ID':replay['correlation_id'],'Content-Type':'application/json','Host':'lab.local'}
            before=total(); st,_=request(workflow_url(replay['path'],replay['correlation_id']),'POST',headers,'{}'); once=total()
            check('first synthetic payment key reaches backend',st==200 and once==before+1,f'HTTP {st}, backend delta {once-before}')
            st,_=request(workflow_url(replay['path'],replay['correlation_id']),'POST',headers,'{}'); after=total()
            check('sequential duplicate payment key rejected before backend',st==replay['status'] and after==once,f'HTTP {st}, backend delta {after-once}')
        guard=p.get('parameter_guard')
        if guard:
            total=lambda:sum(x['count'] for x in states().values())
            headers={**guard['authorization'],'X-Correlation-ID':guard['correlation_id'],'Content-Type':'application/json','Host':'lab.local'}
            before=total(); guarded_path=guard['path']+'?'+urlencode({guard['query']:guard['allowed']}); st,_=request(workflow_url(guarded_path,guard['correlation_id']),'POST',headers,'{}'); once=total()
            check('known synthetic supplier parameter reaches order service',st==200 and once==before+1,f'HTTP {st}, backend delta {once-before}')
            headers['X-Correlation-ID']=guard['correlation_id']+'-tampered'; denied_path=guard['path']+'?'+urlencode({guard['query']:guard['denied']}); st,_=request(workflow_url(denied_path,guard['correlation_id']+'-tampered'),'POST',headers,'{}'); after=total()
            check('tampered supplier parameter rejected before backend',st==403 and after==once,f'HTTP {st}, backend delta {after-once}')
        # A manual-review observation is an OR ELSE fallback only after its order event.
        fallback=w.get('fallback_path')
        if fallback:
            report_root=ROOT/a.scenario/'run/reports'
            fallback_file=report_root/w['fallback_report_file']; fallback_marker=w['fallback_report_marker']
            try: fallback_mtime=fallback_file.stat().st_mtime_ns if fallback_file.is_file() else 0
            except OSError: fallback_mtime=0
            corr=f'{run_id}-fallback'; first=w['phases'][0]
            before_states=states(); st,_=request(workflow_url(first['path'],corr),'POST',{**headers,'X-Correlation-ID':corr},'{}'); after_states=states()
            role=first['role']; delta=after_states.get(role,{}).get('count',0)-before_states.get(role,{}).get('count',0)
            check('fallback start',st==200 and delta==1,f'HTTP {st}, {role} +{delta}')
            before_states=states(); st,_=request(workflow_url(fallback,corr),'POST',{**headers,'X-Correlation-ID':corr},'{}'); after_states=states()
            fallback_role=w.get('route_roles',{}).get(fallback)
            delta=after_states.get(fallback_role,{}).get('count',0)-before_states.get(fallback_role,{}).get('count',0)
            check('OR ELSE manual review',st==200 and delta==1,f'HTTP {st}, {fallback_role} +{delta}')
            def fresh_fallback_report():
                try: return fallback_file.is_file() and fallback_file.stat().st_mtime_ns>fallback_mtime and fallback_marker+corr in fallback_file.read_text(errors='replace')
                except OSError: return False
            fallback_deadline=time.monotonic()+5
            while time.monotonic()<fallback_deadline and not fresh_fallback_report(): time.sleep(.1)
            check('fallback report contains current correlation ID',fresh_fallback_report(),f'file={fallback_file.name}, marker={fallback_marker+corr}')
            # This request tests that the endpoint itself is reachable; without a
            # preceding order it must not produce the IDS fallback report.
            out_of_order=f'{run_id}-manual-only'; before_states=states()
            st,_=request(workflow_url(fallback,out_of_order),'POST',{**headers,'X-Correlation-ID':out_of_order},'{}'); after_states=states()
            delta=after_states.get(fallback_role,{}).get('count',0)-before_states.get(fallback_role,{}).get('count',0)
            check('manual-review endpoint accepts out-of-order request',st==200 and delta==1,f'HTTP {st}, {fallback_role} +{delta}')
            quiet_deadline=time.monotonic()+1.0
            while time.monotonic()<quiet_deadline: time.sleep(.05)
            check('manual-review without order emits no fallback report',not report_has(fallback_file,fallback_marker+out_of_order),out_of_order)
        if a.scenario=='health':
            # Healthcare: a mismatched middle tx must not advance transaction A.
            report_root=ROOT/a.scenario/'run/reports'; report_file=report_root/w['report_file']
            mix_a=f'{run_id}-mix-A'; mix_b=f'{run_id}-mix-B'
            def send_phase(phase,corr):
                h={**headers,'X-Correlation-ID':corr}
                before_states=states(); st,_=request(workflow_url(phase['path'],corr),'POST',h,'{}'); after_states=states()
                role=phase['role']; delta=after_states.get(role,{}).get('count',0)-before_states.get(role,{}).get('count',0)
                other=sum(after_states.get(s['role'],{}).get('count',0)-before_states.get(s['role'],{}).get('count',0) for s in p['services'] if s['role']!=role)
                return st==200 and delta==1 and other==0,st,role,delta,other
            first,middle,last=w['phases']
            for phase,corr in ((first,mix_a),(middle,mix_b),(last,mix_a)):
                ok,st,role,delta,other=send_phase(phase,corr)
                check(f'mixed transaction {corr} reaches {role}',ok,f'HTTP {st}, target +{delta}, other +{other}')
            quiet_deadline=time.monotonic()+1.0
            while time.monotonic()<quiet_deadline: time.sleep(.05)
            check('different transaction ID does not complete original IDS',not report_has(report_file,f'correlation={mix_a}'),mix_a)
            for phase in (middle,last):
                ok,st,role,delta,other=send_phase(phase,mix_a)
                check(f'matching transaction {mix_a} reaches {role}',ok,f'HTTP {st}, target +{delta}, other +{other}')
            flow_deadline=time.monotonic()+5
            while time.monotonic()<flow_deadline and not report_has(report_file,f'correlation={mix_a}'): time.sleep(.1)
            check('async report contains matching correlation ID',report_has(report_file,f'HEALTH_FLOW_COMPLETE correlation={mix_a}'),str(report_file))
        elif a.scenario=='finance':
            # Require the approved and denied outcome reports to retain their own tx IDs.
            report_root=ROOT/a.scenario/'run/reports'
            approved_file=report_root/w['outcome_report_files'][0]; denied_file=report_root/w['outcome_report_files'][1]
            approved_marker=w['outcome_report_markers'][0]; denied_marker=w['outcome_report_markers'][1]
            report_deadline=time.monotonic()+5
            while time.monotonic()<report_deadline and (not report_has(approved_file,ids[0]) or not report_has(denied_file,ids[1])): time.sleep(.1)
            check('async report contains correlation ID',report_has(approved_file,approved_marker+ids[0]),str(approved_file))
            check('denied report contains its transaction ID',report_has(denied_file,denied_marker+ids[1]),str(denied_file))
            check('approved report excludes denied transaction ID',not report_has(approved_file,approved_marker+ids[1]),str(approved_file))
            check('denied report excludes approved transaction ID',not report_has(denied_file,denied_marker+ids[0]),str(denied_file))
            # Mix A payment, B validation and A approval; this must not complete A.
            mix_a=f'{run_id}-mix-A'; mix_b=f'{run_id}-mix-B'
            def send_finance(path,role,corr):
                h={**headers,'X-Correlation-ID':corr}; before_states=states()
                st,_=request(workflow_url(path,corr),'POST',h,'{}'); after_states=states()
                delta=after_states.get(role,{}).get('count',0)-before_states.get(role,{}).get('count',0)
                other=sum(after_states.get(s['role'],{}).get('count',0)-before_states.get(s['role'],{}).get('count',0) for s in p['services'] if s['role']!=role)
                return st==200 and delta==1 and other==0,st,delta,other
            payment,validated=w['phases']; approved_path,denied_path=outcomes
            for path,role,corr in ((payment['path'],payment['role'],mix_a),(validated['path'],validated['role'],mix_b),(approved_path,'authorizer',mix_a)):
                ok,st,delta,other=send_finance(path,role,corr)
                check(f'mixed Finance transaction reaches {role}',ok,f'HTTP {st}, target +{delta}, other +{other}')
            quiet_deadline=time.monotonic()+1.0
            while time.monotonic()<quiet_deadline: time.sleep(.05)
            check('mismatched transaction does not produce approval report',not report_has(approved_file,approved_marker+mix_a),mix_a)
            for path,role in ((validated['path'],validated['role']), (approved_path,'authorizer')):
                ok,st,delta,other=send_finance(path,role,mix_a)
                check(f'matching Finance transaction reaches {role}',ok,f'HTTP {st}, target +{delta}, other +{other}')
            mix_deadline=time.monotonic()+5
            while time.monotonic()<mix_deadline and not report_has(approved_file,approved_marker+mix_a): time.sleep(.1)
            check('matching Finance transaction completes approval IDS',report_has(approved_file,approved_marker+mix_a),mix_a)
        elif a.scenario=='supplychain':
            report_root=ROOT/a.scenario/'run/reports'
            flow_file=report_root/w['outcome_report_files'][0]; exception_file=report_root/w['outcome_report_files'][1]
            flow_marker=w['outcome_report_markers'][0]; exception_marker=w['outcome_report_markers'][1]
            primary_file=report_root/w['primary_report_file']; primary_marker=w['primary_report_marker']
            report_deadline=time.monotonic()+5
            while time.monotonic()<report_deadline and (not fresh_report_has(flow_file,flow_marker+ids[0]) or not fresh_report_has(exception_file,exception_marker+ids[1])): time.sleep(.1)
            check('async report contains correlation ID',fresh_report_has(flow_file,flow_marker+ids[0]),str(flow_file))
            check('exception report contains its transaction ID',fresh_report_has(exception_file,exception_marker+ids[1]),str(exception_file))
            check('delivery report excludes exception transaction ID',not report_has(flow_file,flow_marker+ids[1]),str(flow_file))
            check('exception report excludes delivery transaction ID',not report_has(exception_file,exception_marker+ids[0]),str(exception_file))
            for corr in ids:
                primary_deadline=time.monotonic()+5
                while time.monotonic()<primary_deadline and not fresh_report_has(primary_file,primary_marker+corr): time.sleep(.1)
                check(f'OR ELSE primary report retains {corr}',fresh_report_has(primary_file,primary_marker+corr),str(primary_file))
            # A mismatched accepted event must not satisfy A's AND branch.
            mix_a=f'{run_id}-mix-A'; mix_b=f'{run_id}-mix-B'
            route_roles=w['route_roles']
            def send_supply(path,corr):
                role=route_roles[path]; h={**headers,'X-Correlation-ID':corr}; before_states=states()
                st,_=request(workflow_url(path,corr),'POST',h,'{}'); after_states=states()
                delta=after_states.get(role,{}).get('count',0)-before_states.get(role,{}).get('count',0)
                other=sum(after_states.get(svc['role'],{}).get('count',0)-before_states.get(svc['role'],{}).get('count',0) for svc in p['services'] if svc['role']!=role)
                return st==200 and delta==1 and other==0,st,delta,other
            sequence=[('/supply/order',mix_a),('/supply/accepted',mix_b),('/supply/compliance',mix_a),('/supply/delivered',mix_a)]
            for path,corr in sequence:
                ok,st,delta,other=send_supply(path,corr)
                check(f'interleaved Supply event {path} {corr}',ok,f'HTTP {st}, target +{delta}, other +{other}')
            quiet_deadline=time.monotonic()+1.0
            while time.monotonic()<quiet_deadline: time.sleep(.05)
            check('mismatched AND event does not complete transaction A',not report_has(flow_file,flow_marker+mix_a),mix_a)
            for path in ('/supply/accepted','/supply/delivered'):
                ok,st,delta,other=send_supply(path,mix_a)
                check(f'matching Supply event {path} {mix_a}',ok,f'HTTP {st}, target +{delta}, other +{other}')
            mix_deadline=time.monotonic()+5
            while time.monotonic()<mix_deadline and not fresh_report_has(flow_file,flow_marker+mix_a): time.sleep(.1)
            check('matching AND transaction completes delivery report',fresh_report_has(flow_file,flow_marker+mix_a),mix_a)
        else:
            # Preserve the existing generic DOC-002 flow check for other profiles.
            report_file=ROOT/a.scenario/'run/reports'/w['report_file']; deadline=time.monotonic()+3
            while time.monotonic()<deadline and not report_has(report_file,ids[0]): time.sleep(.1)
            check('async report contains correlation ID',report_has(report_file,ids[0]),str(report_file))
        # Healthcare distinguishes report basename, body marker and freshness;
        # other DOC-002 profiles retain their existing timeout-report scan.
        timeout_path=w.get('timeout_path')
        if timeout_path and a.scenario in ('health','finance'):
            report_root=ROOT/a.scenario/'run/reports'; timeout_file=report_root/w.get('timeout_report','')
            timeout_marker=w.get('timeout_report_marker',w.get('timeout_report',''))
            try: previous_mtime=timeout_file.stat().st_mtime_ns if timeout_file.is_file() else 0
            except OSError: previous_mtime=0
            corr=f'{run_id}-timeout'; st,_=request(workflow_url(timeout_path,corr),'POST',{**headers,'X-Correlation-ID':corr},'{}')
            check('timeout trigger accepted',st==200,f'HTTP {st}')
            def fresh_timeout_report():
                try: return timeout_file.is_file() and timeout_file.stat().st_mtime_ns>previous_mtime and timeout_marker in timeout_file.read_text(errors='replace')
                except OSError: return False
            deadline=time.monotonic()+7
            while time.monotonic()<deadline and not fresh_timeout_report(): time.sleep(.1)
            check('timeout report emitted',fresh_timeout_report(),f'file={timeout_file.name}, marker={timeout_marker}, updated after trigger')
        elif timeout_path:
            corr='doc002-timeout'; st,_=request(base+timeout_path,'POST',{**headers,'X-Correlation-ID':corr},'{}')
            check('timeout trigger accepted',st==200,f'HTTP {st}')
            report_root=ROOT/a.scenario/'run/reports'; deadline=time.monotonic()+7; marker=w.get('timeout_report','')
            while time.monotonic()<deadline:
                if report_root.exists() and any(marker in f.read_text(errors='replace') for f in report_root.rglob('*') if f.is_file()): break
                time.sleep(.1)
            check('timeout report emitted',report_root.exists() and any(marker in f.read_text(errors='replace') for f in report_root.rglob('*') if f.is_file()),marker)
    if failures: raise SystemExit(f'{len(failures)} check(s) failed')
if __name__=='__main__': main()
