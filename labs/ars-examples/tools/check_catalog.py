#!/usr/bin/env python3
"""Static catalog/fixture consistency checks; never invokes VA or Docker."""
import json
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
EXPECTED={"ips":12,"set-ip":11,"urlset":8,"dictionary":10,"ids":12,"operators":12,"cooperation":12}
def main():
    errors=[]
    catalog=json.loads((ROOT/'catalog.json').read_text(encoding='utf-8'))
    cases=catalog['examples']
    counts={k:sum(c['category']==k for c in cases) for k in EXPECTED}
    if counts!=EXPECTED: errors.append(f'category counts mismatch: {counts}')
    ids=[c['id'] for c in cases]
    if len(ids)!=len(set(ids)): errors.append('duplicate example IDs')
    ports=[]
    for category,spec in catalog['categories'].items():
        ports.extend(spec[key] for key in ('va_port','control_port','hw_agent_port','sw_agent_port','trace_port','kam_port'))
        conf=(ROOT/category/'examples.conf').read_text(encoding='utf-8')
        for directive in ('LbUser_VA_VRules=examples.ars','LbUser_VA_VReports=run/reports','LbUser_LspCode=../empty.scm'):
            if directive not in conf: errors.append(f'{category}: missing fixture-relative directive {directive}')
        # Compare explicit listener-related values separately, including the trace endpoint.
        expected=[spec['va_port'],spec['hw_agent_port'],spec['sw_agent_port'],spec['kam_port']]
        actual=[int(re.search(r'^LbUser_ListenPort=(\d+)$',conf,re.M).group(1)),int(re.search(r'^LbUser_VA_HwAgentPort=(\d+)$',conf,re.M).group(1)),int(re.search(r'^LbUser_VA_SwAgentPort=(\d+)$',conf,re.M).group(1)),int(re.search(r'^LbUser_VA_KAM_CommandPort=(\d+)$',conf,re.M).group(1))]
        if actual!=expected: errors.append(f'{category}: port profile/config mismatch {actual} != {expected}')
        trace=int(re.search(r'^LbUser_VA_TraceDomain=127\.0\.0\.1:(\d+)$',conf,re.M).group(1))
        if trace!=spec['trace_port']: errors.append(f'{category}: trace port mismatch')
        init=int(re.search(r'^LbUser_Initialize=127\.0\.0\.1:(\d+)$',conf,re.M).group(1))
        vlisten=int(re.search(r'^LbUser_VListenIpPort=127\.0\.0\.1:(\d+)$',conf,re.M).group(1))
        if init!=spec['control_port'] or vlisten!=spec['control_port']: errors.append(f'{category}: control/observation port mismatch')
        if 'LbUser_OutIp=127.0.0.1' not in conf or 'LbUser_ListenIp=127.0.0.1' not in conf: errors.append(f'{category}: non-loopback bind setting')
        if 'LbUser_LspCode=../empty.scm' not in conf: errors.append(f'{category}: shared initializer path mismatch')
    if len(ports)!=len(set(ports)): errors.append('duplicate category support ports')
    runner=(ROOT/'run_suite.py').read_text(encoding='utf-8')
    required_runtime=['francoarcieri/dcssf:07.05','"--net","host"','/new_devs/usr/local/mtfa-guile-libs/share/guile/site/3.0/','/new_devs/usr/local/mtfa-guile-libs/lib/:/new_devs/usr/local/shared/lib/','"--entrypoint","/va"']
    for token in required_runtime:
        if token not in runner: errors.append(f'runner missing authoritative runtime item {token}')
    if '/volume1' + ':/volume1' in runner: errors.append('portable runner must not mount the designer source tree')
    for case in cases:
        fixture=ROOT/case['fixture']
        if not fixture.is_file(): errors.append(f"{case['id']}: missing fixture {case['fixture']}"); continue
        text=fixture.read_text(encoding='utf-8')
        if case['rule'].strip() not in text: errors.append(f"{case['id']}: catalog rule differs from fixture")
        if case.get('status') not in {'DOCUMENTED','STATICALLY CHECKED','RUNTIME QUALIFIED','BLOCKED','FUTURE'}: errors.append(f"{case['id']}: invalid status")
        if case.get('runtime_status') not in {'DOCUMENTED','STATICALLY CHECKED','RUNTIME QUALIFIED','BLOCKED','FUTURE'}: errors.append(f"{case['id']}: invalid runtime_status")
        if not case.get('steps'): errors.append(f"{case['id']}: no reproducible HTTP step")
        report=case.get('report') or case.get('report_absent')
        if report and ('/' in report['file'] or report['file'] in {'','.','..'}): errors.append(f"{case['id']}: report path must be a basename")
        for step in case.get('steps',[]):
            spec=catalog['categories'][case['category']]
            if step.get('source_port') and not (34100<=step['source_port']<34200): errors.append(f"{case['id']}: source port outside reserved test interval")
            for key in ('report_absent','wait_report'):
                value=step.get(key)
                if value and ('/' in value.get('file','') or value.get('file') in {'','.','..'}): errors.append(f"{case['id']}: invalid step report basename")
    for category,expected in EXPECTED.items():
        ars=(ROOT/category/'examples.ars').read_text(encoding='utf-8')
        for case in (c for c in cases if c['category']==category):
            kind,name=re.match(r'DEFINE\s+(IPS|IDS)\s+"([^"\n]+)"',case['rule']).groups()
            if not re.search(rf'^DEFINE\s+{kind}\s+"{re.escape(name)}"',ars,re.M): errors.append(f"{case['id']}: declared rule name absent")
        if category=='ips':
            for specific,general in [('ex_ips_04','ex_ips_04_route'),('ex_ips_06','ex_ips_06_route'),('ex_ips_09','ex_ips_09_route')]:
                try:
                    if ars.index(f'DEFINE IPS "{specific}"') > ars.index(f'DEFINE IPS "{general}"'):
                        errors.append(f'{specific}: specific rule must precede forwarding rule {general}')
                except ValueError: errors.append(f'{specific}/{general}: declaration missing')
        if category=='set-ip':
            for route,ids in [('ex_set_03_add_route','ex_set_03_add'),('ex_set_04_del_route','ex_set_04_del')]:
                if not re.search(rf'^DEFINE IPS "{route}"[\s\S]*?ACTION tcp\.redirect',ars,re.M): errors.append(f'{route}: SET mutation request must reach backend')
                if not re.search(rf'^DEFINE IDS "{ids}"[\s\S]*?obs\.event is net\.send[\s\S]*?ACTION (?:ADD|DEL) http\.query',ars,re.M): errors.append(f'{ids}: query-based SET mutation must be in an observed IDS action')
            for report,marker in [('set_03','SET-03-ADDED'),('set_04','SET-04-REMOVED')]:
                if f'REPORT {report} {{ "{marker}" }}' not in ars: errors.append(f'{report}: missing mutation-completion report')
        if category=='cooperation':
            for route,path in [('ex_co_04_start_route','/ex/co4/start'),('ex_co_04_end_route','/ex/co4/end'),('ex_co_10_start_route','/ex/co10/start'),('ex_co_10_end_route','/ex/co10/end'),('ex_co_12_start_route','/ex/co12/start'),('ex_co_12_commit_route','/ex/co12/commit')]:
                if f'DEFINE IPS "{route}"' not in ars or path not in ars: errors.append(f'{route}: required forwarding declaration/path missing')
        if category=='operators':
            for eid,marker in [('OP-08','OP-08-PRIMARY'),('OP-09','OP-09-FALLBACK')]:
                case=next(c for c in cases if c['id']==eid)
                report=case.get('report',{})
                if marker not in case['rule'] or report.get('marker')!=marker: errors.append(f'{eid}: catalog report marker must match the selected OR ELSE branch')
        if category=='set-ip':
            case=next(c for c in cases if c['id']=='SET-04')
            steps=case.get('steps',[])
            if len(steps)!=3: errors.append('SET-04: expected initial membership, DEL/report, and post-DEL forwarding steps')
            else:
                if (steps[0].get('status'),steps[0].get('body_contains'),steps[0].get('backend_delta'))!=(403,'SET-04-STILL-BLOCKED',0): errors.append('SET-04: initial membership oracle must deny inline without forwarding')
                if steps[1].get('wait_report',{}).get('marker')!='SET-04-REMOVED': errors.append('SET-04: post-DEL step must wait for the fresh IDS report')
                if (steps[2].get('status'),steps[2].get('body_contains'),steps[2].get('backend_delta'))!=(200,'ars-examples',1): errors.append('SET-04: after DEL the absent member must fall through to backend forwarding')
    runner=(ROOT/'run_suite.py').read_text(encoding='utf-8')
    backend=(ROOT/'backend.py').read_text(encoding='utf-8')
    for token in ('LOCK_NB','SO_REUSEADDR','pass_fds=','diagnose_port','infrastructure_errors','with_suffix(".json.tmp")','FIXTURE_BACKEND_ENDPOINT','["docker","stop","--time","5",container]','f"/lab/{category}"','IMAGE,"examples.conf"','policy_loaded_and_inline_ips_applied','forwarding_to_backend','backend_counter_reset'):
        if token not in runner: errors.append(f'runner missing isolation/reporting behavior {token}')
    if 'req.host,timeout=req.timeout' in runner: errors.append('SourcePortHandler drops urllib connection arguments')
    if 'lambda host,**kwargs' not in runner or '**kwargs' not in runner: errors.append('SourcePortHandler does not forward urllib connection kwargs')
    if 'probe was not completed' not in runner: errors.append('failed observe-only probes must not be reported as semantic SKIP')
    if '--listen-fd' not in runner or 'socket.fromfd' not in backend or '127.0.0.1' not in backend:
        errors.append('backend socket reservation/inheritance contract missing')
    if errors:
        for error in errors: print('FAIL',error)
        return 1
    print(f'PASS catalog/fixture coherence: {len(cases)} records, counts={counts}')
    return 0
if __name__=='__main__': raise SystemExit(main())
