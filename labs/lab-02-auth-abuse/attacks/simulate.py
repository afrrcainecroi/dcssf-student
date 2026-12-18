#!/usr/bin/env python3
"""Two synthetic, low-volume credential attempts against loopback only."""
import argparse
from urllib.error import HTTPError,URLError
from urllib.request import Request,urlopen

def post(base,user):
 data=f'username={user}&password=fake-invalid'.encode()
 q=Request(base+'/auth/login',data=data,headers={'Content-Type':'application/x-www-form-urlencoded'},method='POST')
 try:
  with urlopen(q,timeout=3) as r: print('HTTP',r.status,r.read().decode())
 except HTTPError as e: print('HTTP',e.code,e.read().decode())
 except (URLError,TimeoutError,OSError) as e: raise SystemExit(f'local lab request failed: {e}')
def main():
 p=argparse.ArgumentParser();p.add_argument('--base',default='http://127.0.0.1:32693');a=p.parse_args()
 if not a.base.startswith(('http://127.0.0.1:','http://localhost:')):raise SystemExit('refusing non-loopback target')
 post(a.base,'student-01');post(a.base,'student-02')
 print('Two attempts only; both usernames and password are synthetic.')
if __name__=='__main__':main()
