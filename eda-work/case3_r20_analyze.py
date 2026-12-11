from pathlib import Path
from collections import Counter
import json
import re

root = Path(__file__).resolve().parent
before_path = root / 'case3_r19_online_reopen.net'
after_path = root / 'case3_r20_l30_series_reopen.net'

def parse(path):
    lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
    components, nets = {}, {}
    i = 0
    while i < len(lines):
        s = lines[i].strip()
        if s == '[':
            block, designator = [], None
            i += 1
            while i < len(lines) and lines[i].strip() != ']':
                if lines[i].strip():
                    block.append(lines[i].strip())
                if lines[i].strip() == 'DESIGNATOR' and i + 1 < len(lines):
                    designator = lines[i + 1].strip()
                i += 1
            if designator:
                components[designator] = Counter(block)
        elif s == '(' and i + 2 < len(lines):
            name, pins = lines[i + 1].strip(), []
            i += 2
            while i < len(lines) and lines[i].strip() != ')':
                token = lines[i].strip().split()[0] if lines[i].strip() else ''
                if re.match(r'^[^-]+-[^-]+$', token):
                    pins.append(token)
                i += 1
            nets[name] = sorted(pins)
        i += 1
    return components, nets

bc, bn = parse(before_path)
ac, an = parse(after_path)
node_net = {pin: name for name, pins in an.items() for pin in pins}
input_nodes = ['C56-2', 'C57-2', 'C58-2', 'L30-1']
gate_nodes = ['L30-2', 'C69-2', 'R30-2', 'Q_PA2-1']
input_nets = {node_net.get(n) for n in input_nodes}
gate_nets = {node_net.get(n) for n in gate_nodes}
checks = {
    'component_count_92': len(ac) == 92,
    'input_match_nodes_together': len(input_nets) == 1 and None not in input_nets,
    'gate_nodes_together': len(gate_nets) == 1 and None not in gate_nets,
    'L30_is_series': input_nets != gate_nets,
    'L30_not_grounded': node_net.get('L30-1') != 'GND' and node_net.get('L30-2') != 'GND',
    'PA_OUT_unchanged': an.get('PA_OUT') == sorted(['C48-2', 'C43-1', 'C56-1']),
    'PA2_OUT_unchanged': an.get('PA2_OUT') == sorted(['C62-2', 'U4-11']),
    'PA2_VGG_unchanged': an.get('PA2_VGG') == sorted(['R30-1', 'R31-2', 'R32-2', 'C66-2', 'C67-2', 'C68-2']),
    'GND_removed_only_L30': sorted(set(bn['GND']) - set(an['GND'])) == ['L30-1'] and not set(an['GND']) - set(bn['GND']),
}
component_differences = [d for d in sorted(set(bc) | set(ac)) if bc.get(d) != ac.get(d)]
named_net_differences = [n for n in sorted(set(bn) & set(an)) if not n.startswith('$') and bn[n] != an[n]]
reopen = json.loads((root / 'case3_r20_reopen_verify.json').read_text(encoding='utf-8'))
erc = reopen.get('erc') or []
errors = [e for e in erc if e.get('type') in ('error', 'fatalError')]
result = {
    'before': before_path.name,
    'after': after_path.name,
    'checks': checks,
    'topologyPass': all(checks.values()),
    'componentDifferences': component_differences,
    'namedNetDifferences': named_net_differences,
    'inputNet': sorted(input_nets),
    'gateNet': sorted(gate_nets),
    'u3FootprintAdded': 'QFN32_L5.0-W5.0-P0.5-EP3.6' in ac.get('U3', {}) and 'QFN32_L5.0-W5.0-P0.5-EP3.6' not in bc.get('U3', {}),
    'ercErrors': errors,
    'ercPass': not errors,
    'onlineSaveReopen': reopen.get('expectedCounts'),
    'pass': all(checks.values()) and not errors,
    'blocker': 'ERC PIN2PAD persists after save/close/reopen; U3 footprint was added in parallel. Do not start PCB before ERC error=0.'
}
(root / 'case3_r20_netcheck.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(result, ensure_ascii=False, indent=2))
