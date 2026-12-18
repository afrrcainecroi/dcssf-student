#!/usr/bin/env python3
"""Bounded DOC-002 abuse replays; target is loopback-only, <=3 requests."""
import argparse
from urllib.error import HTTPError,URLError
from urllib.parse import urlencode
from urllib.request import Request,urlopen

def send(url,method,headers,body=None):
 try:
  with urlopen(Request(url,data=body,headers=headers,method=method),timeout=3) as r: print('HTTP',r.status,r.read().decode(errors='replace'))
 except HTTPError as e: print('HTTP',e.code,e.read().decode(errors='replace'))
 except (URLError,TimeoutError,OSError) as e: raise SystemExit(f'local lab request failed: {e}')
def main():
 p=argparse.ArgumentParser();p.add_argument('scenario',choices=('health','finance','supplychain'));p.add_argument('--base');a=p.parse_args()
 ports={'health':32651,'finance':32671,'supplychain':32661};base=a.base or f"http://127.0.0.1:{ports[a.scenario]}"
 if not base.startswith(('http://127.0.0.1:','http://localhost:')):raise SystemExit('refusing non-loopback target')
 if a.scenario=='health':
  for rid in ('SYN-001','SYN-999'):send(base+'/health/record?'+urlencode({'record_id':rid}),'GET',{'X-Lab-Authorization':'health-demo','Host':'lab.local'})
 elif a.scenario=='finance':
  h={'X-Lab-Authorization':'finance-demo','X-Correlation-ID':'attack-replay-1','Content-Type':'application/json','Host':'lab.local'}
  url=base+'/finance/payment?'+urlencode({'tx':'attack-replay-1'})
  send(url,'POST',h,b'{}');send(url,'POST',h,b'{}')
 else:
  for supplier in ('SUP-001','SUP-999'):
   corr='attack-supplier-'+supplier
   h={'X-Lab-Authorization':'supply-demo','X-Correlation-ID':corr,'Content-Type':'application/json','Host':'lab.local'}
   send(base+'/supply/order?'+urlencode({'supplier':supplier,'tx':corr}),'POST',h,b'{}')
if __name__=='__main__':main()
