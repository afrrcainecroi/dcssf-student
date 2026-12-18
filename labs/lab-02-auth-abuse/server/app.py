#!/usr/bin/env python3
"""Synthetic authentication endpoint; fake users only, no password verification."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import parse_qs,urlsplit
import json,os,threading
PORT=32802; TOKEN=os.environ.get('DCSSF_LAB_ADMIN_TOKEN','local-lab-only'); lock=threading.Lock(); events=[]
class H(BaseHTTPRequestHandler):
 def sendj(self,code,obj):
  b=json.dumps(obj,sort_keys=True).encode(); self.send_response(code); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
 def dispatch(self):
  p=urlsplit(self.path)
  if p.path.startswith('/__lab/'):
   if self.client_address[0]!='127.0.0.1' or self.headers.get('X-Lab-Admin')!=TOKEN:return self.sendj(404,{'error':'not found'})
   with lock:
    if p.path.endswith('/reset'):events.clear(); return self.sendj(200,{'ok':True})
    return self.sendj(200,{'count':len(events),'events':list(events)})
  if p.path not in ('/auth/login','/account'):return self.sendj(404,{'error':'not found'})
  n=int(self.headers.get('Content-Length','0') or 0); raw=self.rfile.read(min(n,4096)).decode(errors='replace') if n else ''
  form=parse_qs(raw,keep_blank_values=True); user=form.get('username',[''])[0]
  if p.path=='/auth/login':
   item={'path':p.path,'method':self.command,'username':user,'outcome':'synthetic-failure'}
   with lock:events.append(item)
   return self.sendj(401,{'authenticated':False,'user':user,'lab':'synthetic-only'})
  item={'path':p.path,'method':self.command,'username':parse_qs(p.query).get('username',[''])[0]}
  with lock:events.append(item)
  self.sendj(200,{'ok':True,'user':item['username'],'record':'SYNTHETIC-ACCOUNT'})
 do_GET=dispatch; do_POST=dispatch
 def log_message(self,*_):pass
if __name__=='__main__':ThreadingHTTPServer(('127.0.0.1',PORT),H).serve_forever()
