#!/usr/bin/env python3
"""Generate an isolated VA config from the existing local lab template."""
import json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
profiles=json.loads((ROOT/'tools/profiles.json').read_text())
if len(sys.argv)!=2 or sys.argv[1] not in profiles: raise SystemExit('usage: prepare_config.py cybersecurity|health|supplychain|finance')
name=sys.argv[1]; profile=profiles[name]; scenario=ROOT/name; base=int(profile['control_base'])
# The template is maintained by the existing dcssf WAF lab.
source=ROOT.parents[1]/'waf/internal.conf'
if not (scenario/'lab.ars').is_file():
    raise SystemExit(f'{scenario}/lab.ars is missing; copy starter.ars and author the policy first')
values={'LbUser_VA_VRules':'lab.ars','LbUser_VA_VReports':'run/reports','LbUser_Initialize':f'127.0.0.1:{base}','LbUser_VA_HwAgentPort':str(base+5),'LbUser_VA_SwAgentPort':str(base+6),'LbUser_VA_TraceDomain':f'127.0.0.1:{base+7}','LbUser_VA_KAM_CommandPort':str(base+8),'LbUser_ListenIp':'127.0.0.1','LbUser_ListenPort':str(profile['va_port']),'LbUser_VListenIpPort':f'127.0.0.1:{profile["va_port"]+1}','LbUser_LspCode':'lab.scm'}
if not (scenario/'lab.scm').is_file():
    raise SystemExit(f'{scenario}/lab.scm bootstrap is missing')
lines=[]
for line in source.read_text().splitlines():
 if line.startswith('LbUser_') and '=' in line and line.split('=',1)[0] in values: line=line.split('=',1)[0]+'='+values[line.split('=',1)[0]]
 lines.append(line)
(scenario/'run/reports').mkdir(parents=True,exist_ok=True)
(scenario/'lab.conf').write_text('\n'.join(lines)+'\n')
print(scenario/'lab.conf')
