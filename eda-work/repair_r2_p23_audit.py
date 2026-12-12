import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NETFILE = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / 'eda-work/repair_r2_p23_connected.net'
text = NETFILE.read_text(encoding='utf-8').replace('\r', '')
nets = {m.group(1).strip(): {x.strip().split()[0] for x in m.group(2).splitlines() if x.strip()}
        for m in re.finditer(r'^\(\n([^\n]+)\n(.*?)^\)$', text, re.M | re.S)}
ref_net = {ref: name for name, refs in nets.items() for ref in refs}
checks = []
def same_net(name, refs):
    found = {ref_net.get(ref) for ref in refs}
    ok = None not in found and len(found) == 1
    checks.append({'check': name, 'pass': ok, 'refs': sorted(refs), 'nets': sorted(str(x) for x in found)})
def ref_in_net(name, ref, net):
    ok = ref in nets.get(net, set())
    checks.append({'check': name, 'pass': ok, 'ref': ref, 'expectedNet': net, 'actualNet': ref_net.get(ref)})

same_net('P23输入匹配节点', ['C56-2','C57-2','C58-2','L30-1'])
same_net('L30串联后接栅极/R30/C69', ['L30-2','Q_PA2-1','R30-2','C69-2'])
same_net('漏极馈电与输出匹配节点', ['Q_PA2-3','L32-2','C59-2','C60-2','C70-2','L31-1'])
same_net('输出串联节点', ['L31-2','C61-2','C62-1'])
same_net('栅偏滤波节点', ['R30-1','R31-2','R32-2','C66-2','C67-2','C68-2'])
same_net('7V2磁珠后馈电', ['FB4-2','C63-2','C64-2','C65-2','L32-1'])
for ref in ['C56-1']:
    ref_in_net('一级PA_OUT到二级输入', ref, 'PA_OUT')
for ref in ['R31-1']:
    ref_in_net('两级PA_EN同源', ref, 'PA_EN')
for ref in ['FB4-1']:
    ref_in_net('7V2输入', ref, '7V2')
for ref in ['C62-2']:
    ref_in_net('二级PA2_OUT', ref, 'PA2_OUT')
for ref in ['C57-1','C58-1','C59-1','C60-1','C61-1','C63-1','C64-1','C65-1','C66-1','C67-1','C68-1','C69-1','C70-1','Q_PA2-2','R32-1']:
    ref_in_net(f'{ref}接地', ref, 'GND')
# L30不得任何一端接地。
checks.append({'check':'L30不接地','pass':all(ref_net.get(f'L30-{p}')!='GND' for p in (1,2)),'pin1':ref_net.get('L30-1'),'pin2':ref_net.get('L30-2')})
# P23所有器件引脚均应有网络，不允许移动后悬空。
before = json.loads((ROOT/'eda-work/repair_p22p23_before.json').read_text(encoding='utf-8'))
expected_refs = {f"{p['designator']}-{pin['pinNumber']}" for p in before['pages']['P23']['parts'] for pin in p.get('pins',[])}
missing = sorted(ref for ref in expected_refs if ref not in ref_net)
checks.append({'check':'P23无悬空器件引脚','pass':not missing,'missing':missing})
# P22回归：只允许清理无连接残线，原有电气连接必须保持。
same_net('P22输入匹配节点', ['C40-1','C41-1','C42-1','L20-1'])
same_net('P22射频栅极节点', ['L20-2','R22-2','Q1-1'])
same_net('P22栅偏分压节点', ['R22-1','R23-2','R24-1'])
same_net('P22 T1基极节点', ['R20-2','T1-1','R21-1'])
same_net('P22 T1集电极节点', ['T1-3','R5-2','R6-2'])
same_net('P22 Q3栅极节点', ['Q3-1','R6-1'])
same_net('P22漏极馈电节点', ['Q1-3','L22-1','L23-2','C46-1'])
same_net('P22输出串联节点', ['L22-2','C48-1'])
same_net('两级PA_EN同源含P22', ['R23-1','Q3-3','C49-1','C50-1','C51-1','R31-1'])
ref_in_net('P22 PA_IN', 'C40-2', 'PA_IN')
ref_in_net('P22 DIO7', 'R20-1', 'DIO7')
ref_in_net('P22/P23 PA_OUT级联', 'C48-2', 'PA_OUT')
ref_in_net('P22 Q3源极P3V3', 'Q3-2', 'P3V3')
ref_in_net('P22漏极电源3V6', 'L23-1', '3V6')
p22_refs = {f"{p['designator']}-{pin['pinNumber']}" for p in before['pages']['P22']['parts'] for pin in p.get('pins',[])}
p22_missing = sorted(ref for ref in p22_refs if ref not in ref_net)
checks.append({'check':'P22无悬空器件引脚','pass':not p22_missing,'missing':p22_missing})
result = {'netlist':str(NETFILE),'checksPassed':sum(c['pass'] for c in checks),'checksTotal':len(checks),'failed':[c for c in checks if not c['pass']],'checks':checks}
(ROOT/'eda-work/repair_r2_p23_audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))
if result['failed']:
    raise SystemExit(1)
