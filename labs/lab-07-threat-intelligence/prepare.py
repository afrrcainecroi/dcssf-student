#!/usr/bin/env python3
"""Offline TI preparation exercise: validate KEV and emit analyst review CSV only."""
import argparse,csv,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
FIXTURE=ROOT/'fixtures/kev-valid.json'
def main():
 p=argparse.ArgumentParser();p.add_argument('--input',type=Path,default=FIXTURE);p.add_argument('--output',type=Path,default=ROOT/'fixtures/review.csv');a=p.parse_args()
 if not a.input.is_file():raise SystemExit('input fixture missing')
 if not a.output.resolve().is_relative_to(ROOT.resolve()):raise SystemExit('output must remain inside LAB-07')
 obj=json.loads(a.input.read_text(encoding='utf-8')); rows=obj.get('vulnerabilities')
 if not isinstance(rows,list) or not rows:raise SystemExit('no validated vulnerability records')
 a.output.parent.mkdir(parents=True,exist_ok=True)
 with a.output.open('w',newline='',encoding='utf-8') as f:
  w=csv.writer(f);w.writerow(['cve','vendor','product','date_added','required_action','disposition'])
  for x in rows:w.writerow([x.get('cveID',''),x.get('vendorProject',''),x.get('product',''),x.get('dateAdded',''),x.get('requiredAction',''),'MANUAL_REVIEW_ONLY'])
 print(f'Prepared {len(rows)} synthetic indicator(s) for manual review: {a.output}')
 print('No network, VA, ARS generation, runtime indicator match, or blocking was performed.')
if __name__=='__main__':main()
