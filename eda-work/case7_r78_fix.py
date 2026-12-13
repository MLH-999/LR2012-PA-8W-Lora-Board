# R78 驱动：A阶段删线网标签（5页），B阶段按引脚重加
import sys, json, os
sys.path.insert(0, 'eda-work')
import eda_local

eda_local.SID = os.environ['EDA_SID']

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

base = nets('eda-work/case6_r19_full.net')
named = sorted(n for n in base if not n.startswith('$'))
pages = ['P1_CHARGER', 'P2_POWER', 'P3_MODPOWER', 'P4_MCU_HMI', 'P5_MODULES']

print('=== A阶段：删除线网标签 ===')
for pg in pages:
    v = eda_local.run(code_file='eda-work/case7_r78_fix.js',
                      args={'phase': 'A', 'pageName': pg, 'namedNets': named}, timeout='300000')
    print(pg, json.dumps(v, ensure_ascii=False)[:200])

print('=== B阶段：按引脚重加 ===')
# 基线 net->pins 反查
from collections import defaultdict
net_pins = defaultdict(list)
for n, ps in base.items():
    if n.startswith('$'): continue
    for p in ps:
        d, pin = p.rsplit('-', 1)
        net_pins[n].append({'des': d, 'pin': pin, 'net': n})
for pg in pages:
    tg = []
    # 每个网名取全部引脚；同页同组去重在JS内做
    for n in named:
        tg.extend(net_pins[n])
    v = eda_local.run(code_file='eda-work/case7_r78_fix.js',
                      args={'phase': 'B', 'pageName': pg, 'pinTargets': tg}, timeout='600000')
    print(pg, json.dumps(v, ensure_ascii=False)[:400])
print('done')
