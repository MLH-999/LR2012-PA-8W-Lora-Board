import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NETFILE = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / 'eda-work/power_audit_r2_connected.net'
OUTFILE = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else ROOT / 'eda-work/power_audit_r2_checks.json'

def load_nets(path):
    text = path.read_text(encoding='utf-8').replace('\r', '')
    return {m.group(1).strip(): {x.strip().split()[0] for x in m.group(2).splitlines() if x.strip()}
            for m in re.finditer(r'^\(\n([^\n]+)\n(.*?)^\)$', text, re.M | re.S)}

nets = load_nets(NETFILE)
ref_net = {ref: name for name, refs in nets.items() for ref in refs}
checks = []

def same_net(name, expected_net, refs):
    actual = nets.get(expected_net, set())
    expected = set(refs)
    ok = expected.issubset(actual)
    checks.append({'check': name, 'pass': ok, 'expectedNet': expected_net,
                   'missing': sorted(expected - actual), 'actualRefs': sorted(actual)})

def ref_in_net(name, ref, expected_net):
    actual = ref_net.get(ref)
    checks.append({'check': name, 'pass': actual == expected_net, 'ref': ref,
                   'expectedNet': expected_net, 'actualNet': actual})

same_net('VDCC1仅接磁珠输入', 'VDCC1', ['U3-12', 'FB1-1'])
same_net('VDCC2磁珠后与滤波电容', 'VDCC', ['U3-26', 'FB1-2', 'C16-2', 'C17-2'])
same_net('VBAT磁珠馈电及470pF/4.7uF', 'VBAT', ['U3-17', 'FB2-2', 'C52-1', 'C53-1'])
same_net('VPAX1磁珠输入及2.2uF', 'VPAX1', ['U3-13', 'FB3-1', 'C54-1'])
same_net('VPAX2磁珠输出及2.2uF', 'VPAX', ['U3-2', 'FB3-2', 'C55-1'])
ref_in_net('FB2输入接P3V3', 'FB2-1', 'P3V3')
for ref in ['C16-1', 'C17-1', 'C52-2', 'C53-2', 'C54-2', 'C55-2']:
    ref_in_net(f'{ref}接地', ref, 'GND')
same_net('VR_PA去耦', 'VR_PA', ['U3-1', 'C11-2', 'C18-2', 'L6-2'])
for ref in ['C11-1', 'C18-1', 'U3-15', 'U3-30', 'U3-33']:
    ref_in_net(f'{ref}接地', ref, 'GND')
ref_in_net('SIMO LXB接L7-1', 'U3-14', ref_net.get('L7-1'))
ref_in_net('SIMO LXA接L7-2', 'U3-16', ref_net.get('L7-2'))
checks.append({'check': 'SIMO两端不得短路', 'pass': ref_net.get('L7-1') != ref_net.get('L7-2'),
               'L7-1': ref_net.get('L7-1'), 'L7-2': ref_net.get('L7-2')})
same_net('32M晶振XTA', ref_net.get('U3-4', ''), ['U3-4', 'Y2-1', 'C19-2'])
same_net('32M晶振XTB', ref_net.get('U3-5', ''), ['U3-5', 'Y2-3', 'C20-2'])
for ref in ['C19-1', 'C20-1']:
    ref_in_net(f'{ref}接地', ref, 'GND')
same_net('NRESET上拉及滤波', 'NRESET', ['U3-20', 'R4-1', 'C21-2', 'J1-8'])
ref_in_net('NRESET上拉P3V3', 'R4-2', 'P3V3')
ref_in_net('NRESET电容接地', 'C21-1', 'GND')
for ref in ['U4-8', 'U4-9']:
    ref_in_net(f'{ref}射频开关供电', ref, 'P3V3')
for ref in ['U4-12', 'U4-13']:
    ref_in_net(f'{ref}射频开关EP接地', ref, 'GND')

# Only the ten formerly floating power-component pins may change net membership.
before = load_nets(ROOT / 'eda-work/power_audit_r1_current.net')
before_ref = {ref: name for name, refs in before.items() for ref in refs}
allowed = {f'{part}-{pin}' for part in ['FB2', 'C52', 'C53', 'C54', 'C55'] for pin in [1, 2]}
changed = sorted(ref for ref in set(before_ref) | set(ref_net) if before_ref.get(ref) != ref_net.get(ref))
unexpected = [ref for ref in changed if ref not in allowed]
checks.append({'check': '其它器件引脚网络零变化', 'pass': not unexpected,
               'changedRefs': changed, 'unexpectedRefs': unexpected})
missing_power = sorted(ref for ref in [f'{p}-{n}' for p in ['FB1', 'FB2', 'FB3', 'C11', 'C14', 'C15', 'C16', 'C17', 'C18', 'C19', 'C20', 'C21', 'C52', 'C53', 'C54', 'C55'] for n in [1, 2]] if ref not in ref_net)
checks.append({'check': '电源及去耦器件无悬空引脚', 'pass': not missing_power, 'missing': missing_power})
result = {'netlist': str(NETFILE), 'checksPassed': sum(c['pass'] for c in checks),
          'checksTotal': len(checks), 'failed': [c for c in checks if not c['pass']], 'checks': checks}
OUTFILE.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'checksPassed': result['checksPassed'], 'checksTotal': result['checksTotal'],
                  'failed': result['failed']}, ensure_ascii=False, indent=2))
if result['failed']:
    raise SystemExit(1)
