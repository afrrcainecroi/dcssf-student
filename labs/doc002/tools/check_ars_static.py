#!/usr/bin/env python3
"""Lightweight static ARS structure guard; this is not an ARS parser/compiler."""
import argparse
import re
import sys
from pathlib import Path

RULE_HEADER = re.compile(r'^DEFINE\s+(IPS|IDS)\s+"([^"\r\n]+)"(?:\s+TIMEOUT\s+\d+)?\s*$', re.IGNORECASE)
RULE_START = re.compile(r'^DEFINE\s+(IPS|IDS)\b', re.IGNORECASE)
TOP_LEVEL = re.compile(r'^DEFINE\s+(?:DICTIONARY|OBSERVABLE|URLSET|IPSET|SET|TIMESET)\b', re.IGNORECASE)


def strip_comments_and_check_quotes(line, filename, line_number, errors, in_block_comment):
    source=[]; code=[]; quoted=False; escaped=False; i=0
    while i < len(line):
        ch=line[i]
        if in_block_comment:
            if line.startswith('*)',i):
                in_block_comment=False; i+=2
            else:
                i+=1
            continue
        if quoted:
            source.append(ch); code.append(' ')
            if escaped: escaped=False
            elif ch == '\\': escaped=True
            elif ch == '"': quoted=False
            i+=1; continue
        if ch == '"':
            quoted=True; source.append(ch); code.append(' '); i+=1; continue
        if line.startswith('(*',i):
            in_block_comment=True; i+=2; continue
        if line.startswith('//',i):
            break
        source.append(ch); code.append(ch); i+=1
    if quoted:
        errors.append(f'{filename}:{line_number}: unbalanced double quote')
    return ''.join(source), ''.join(code), in_block_comment


def check_file(path, require_ids_action=False):
    errors=[]; seen=set(); active=None; top_statement=False; in_block_comment=False
    stack=[]
    try:
        lines=path.read_text(encoding='utf-8').splitlines()
    except (OSError, UnicodeError) as exc:
        return [f'{path}: cannot read: {exc}']
    for number, raw in enumerate(lines, 1):
        source, code, in_block_comment=strip_comments_and_check_quotes(raw,path,number,errors,in_block_comment)
        text=code.strip(); source_text=source.strip()
        if not text:
            continue
        for column,ch in enumerate(text,1):
            if ch in '([{': stack.append((ch,number,column))
            elif ch in ')]}':
                expected={')':'(',']':'[','}':'{'}[ch]
                if not stack or stack[-1][0]!=expected:
                    errors.append(f'{path}:{number}: unmatched closing delimiter {ch}')
                else: stack.pop()
        if active is not None:
            if RULE_START.match(source_text):
                errors.append(f'{path}:{number}: nested rule declaration before prior rule terminator')
            if re.search(r'\bCONDITION\b',text): active['condition']=True
            if re.search(r'\bACTION\b',text): active['action']=True
            if text==';':
                if not active['condition']:
                    errors.append(f"{path}:{active['line']}: {active['kind']} {active['name']} has no CONDITION")
                if active['kind']=='IPS' or require_ids_action:
                    if not active['action']:
                        errors.append(f"{path}:{active['line']}: {active['kind']} {active['name']} has no ACTION")
                if len(stack)!=active['delimiter_depth']:
                    errors.append(f"{path}:{number}: unbalanced delimiters in {active['kind']} {active['name']}")
                active=None
            continue
        if top_statement:
            if ';' in text: top_statement=False
            continue
        if RULE_START.match(source_text):
            header=RULE_HEADER.fullmatch(source_text)
            if not header:
                errors.append(f'{path}:{number}: malformed IPS/IDS declaration header')
                continue
            kind,name=header.group(1).upper(),header.group(2)
            if name in seen: errors.append(f'{path}:{number}: duplicate {kind} declaration name {name!r}')
            seen.add(name)
            active={'kind':kind,'name':name,'line':number,'condition':False,'action':False,'delimiter_depth':len(stack)}
        elif source_text.upper().startswith('DEFINE '):
            if not TOP_LEVEL.match(source_text): errors.append(f'{path}:{number}: unsupported top-level declaration')
            if ';' not in text: top_statement=True
        else:
            errors.append(f'{path}:{number}: unexpected text outside an IPS/IDS declaration')
    if in_block_comment: errors.append(f'{path}: unterminated (* ... *) comment')
    if active is not None: errors.append(f"{path}:{active['line']}: unterminated {active['kind']} declaration {active['name']!r}")
    if top_statement: errors.append(f'{path}: unterminated top-level DEFINE statement')
    for ch,number,column in stack: errors.append(f'{path}:{number}:{column}: unclosed delimiter {ch}')
    return errors


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--require-ids-action',action='store_true',help='also require ACTION in every IDS; useful for complete policy fixtures')
    parser.add_argument('files',nargs='+',type=Path,help='ARS file(s) to inspect')
    args=parser.parse_args(); errors=[]
    for path in args.files: errors.extend(check_file(path,args.require_ids_action))
    if errors:
        for error in errors: print('FAIL',error,file=sys.stderr)
        return 1
    for path in args.files: print('PASS',path)
    return 0

if __name__=='__main__':
    raise SystemExit(main())
