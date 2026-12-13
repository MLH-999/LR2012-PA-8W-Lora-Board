# R76 验收：网表语义对比基线
import sys

def nets(p):
    lines = open(p, encoding='utf-8', errors='replace').read().replace('\r\r\n', '\n').replace('\r\n', '\n').splitlines()
    out = {}; cur = None; started = False
    for l in lines:
        s = l.strip()
        if s == '(': started = True; cur = None; continue
        if not started: continue
        if cur is None: cur = s; out.setdefault(cur, set())
        elif s == ')': cur = None
        else: out[cur].add(s.split()[0])
    return out

a = nets('eda-work/case6_r19_full.net')
b = nets(sys.argv[1])
ka, kb = set(a), set(b)
print('baseline/now:', len(ka), len(kb))
print('only baseline:', sorted(ka - kb))
print('only now:', sorted(kb - ka))
bad = [n for n in ka & kb if a[n] != b[n]]
print('pin-diff:', len(bad), bad[:15])
print('RESULT:', 'PASS' if ka == kb and not bad else 'FAIL')
