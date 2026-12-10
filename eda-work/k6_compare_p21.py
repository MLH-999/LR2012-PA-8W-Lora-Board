import json
import re
from pathlib import Path

from k6_parse_netlist import parse

md = Path('LR2012_网表_TX_RX_ANT_v4.md').read_text(encoding='utf-8')
section = md.split('## P21 全部网络', 1)[1]
expected = {}
for line in section.splitlines():
    m = re.match(r'^\|\s*([^|]*?)\s*\|\s*([^|]*?)\s*\|\s*$', line)
    if not m or m.group(1).strip() in ('网络', '---') or set(m.group(1).strip()) == {'-'}:
        continue
    net = m.group(1).strip()
    pin_text = m.group(2)
    while re.search(r'\([^()]*\)', pin_text):
        pin_text = re.sub(r'\([^()]*\)', '', pin_text)
    pins = re.findall(r'([A-Za-z0-9_]+)\.(\d+)', pin_text)
    expected[net] = sorted(f'{d}-{p}' for d, p in pins)
actual_all = parse('p22_netlist_final.net')
p21_designators = {p.rsplit('-', 1)[0] for pins in expected.values() for p in pins}
actual = {net: sorted(p for p in pins if p.rsplit('-', 1)[0] in p21_designators) for net, pins in actual_all.items()}
actual = {net: pins for net, pins in actual.items() if pins}
# 本阶段明确允许的 P21 变化：L14 转到 PA_IN；RF2 转到 PA_OUT；DIO7 跨页增加 R20。
expected_adjusted = {net: list(pins) for net, pins in expected.items()}
for net, pins in expected_adjusted.items():
    if 'L14-2' in pins:
        pins.remove('L14-2')
    if 'U4-11' in pins:
        pins.remove('U4-11')
    if 'L5-2' in pins:
        pins.remove('L5-2')
    if 'C10-2' in pins:
        pins.remove('C10-2')
expected_adjusted['PA_IN'] = ['C10-2', 'L14-2', 'L5-2']
expected_adjusted['PA_OUT'] = ['U4-11']
expected_adjusted = {net: sorted(pins) for net, pins in expected_adjusted.items() if net and pins}

# 对每个基准网络找重叠最多的实际网络，忽略自动网络名编号变化。
rows = []
used_actual = set()
for net, pins in expected_adjusted.items():
    if not pins:
        continue
    candidates = []
    for actual_net, actual_pins in actual.items():
        overlap = len(set(pins) & set(actual_pins))
        if overlap:
            candidates.append((overlap, -len(set(pins) ^ set(actual_pins)), actual_net))
    if not candidates:
        rows.append({'expectedNet': net, 'expected': pins, 'actualNet': None, 'actual': []})
        continue
    actual_net = max(candidates)[2]
    used_actual.add(actual_net)
    ap = actual[actual_net]
    if ap != pins:
        rows.append({'expectedNet': net, 'expected': pins, 'actualNet': actual_net, 'actual': ap, 'missing': sorted(set(pins)-set(ap)), 'extra': sorted(set(ap)-set(pins))})
# 只列没有基准重叠的 P21 网络；PA 新网络例外已列出。
extra_nets = {net: pins for net, pins in actual.items() if net not in used_actual and not any(set(pins) & set(p) for p in expected_adjusted.values())}
result = {'mismatches': rows, 'unmatchedActualNets': extra_nets, 'expectedNetCount': len(expected_adjusted), 'actualP21NetCount': len(actual)}
Path('p21_v4_compare.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(result, ensure_ascii=False, indent=2))
