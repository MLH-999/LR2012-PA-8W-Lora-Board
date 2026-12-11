from pathlib import Path
from collections import Counter
import json
import re
import sys

root = Path(__file__).resolve().parent
before_name = sys.argv[1] if len(sys.argv) > 1 else 'case3_r20_l30_series_reopen.net'
after_name = sys.argv[2] if len(sys.argv) > 2 else 'case3_r21_u3_ep33.net'
verify_name = sys.argv[3] if len(sys.argv) > 3 else 'case3_r21_verify.json'
out_name = sys.argv[4] if len(sys.argv) > 4 else 'case3_r21_netcheck.json'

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

bc, bn = parse(root / before_name)
ac, an = parse(root / after_name)
node_net = {pin: name for name, pins in an.items() for pin in pins}
input_nodes = ['C56-2', 'C57-2', 'C58-2', 'L30-1']
gate_nodes = ['L30-2', 'C69-2', 'R30-2', 'Q_PA2-1']
input_nets = {node_net.get(n) for n in input_nodes}
gate_nets = {node_net.get(n) for n in gate_nodes}
net_differences = {n: {'before': bn.get(n), 'after': an.get(n)} for n in sorted(set(bn) | set(an)) if bn.get(n) != an.get(n)}
component_differences = [d for d in sorted(set(bc) | set(ac)) if bc.get(d) != ac.get(d)]
expected_gnd_before = sorted((set(bn.get('GND', [])) - {'U3-0'}) | {'U3-33'})
checks = {
    'component_count_92': len(ac) == 92,
    'input_match_nodes_together': len(input_nets) == 1 and None not in input_nets,
    'gate_nodes_together': len(gate_nets) == 1 and None not in gate_nets,
    'L30_is_series': input_nets != gate_nets,
    'L30_not_grounded': node_net.get('L30-1') != 'GND' and node_net.get('L30-2') != 'GND',
    'PA_OUT_unchanged': an.get('PA_OUT') == sorted(['C48-2', 'C43-1', 'C56-1']),
    'PA2_OUT_unchanged': an.get('PA2_OUT') == sorted(['C62-2', 'U4-11']),
    'PA2_VGG_unchanged': an.get('PA2_VGG') == sorted(['R30-1', 'R31-2', 'R32-2', 'C66-2', 'C67-2', 'C68-2']),
    'only_GND_net_changed': list(net_differences) == ['GND'],
    'GND_only_U3_0_to_33': an.get('GND') == expected_gnd_before,
    'U3_0_absent': all('U3-0' not in pins for pins in an.values()),
    'U3_33_grounded': node_net.get('U3-33') == 'GND',
    'component_records_unchanged': not component_differences,
}
verify = json.loads((root / verify_name).read_text(encoding='utf-8'))
erc = verify.get('erc') or []
errors = [e for e in erc if e.get('type') in ('error', 'fatalError')]
result = {
    'before': before_name,
    'after': after_name,
    'checks': checks,
    'topologyPass': all(checks.values()),
    'componentDifferences': component_differences,
    'netDifferences': net_differences,
    'inputNet': sorted(input_nets),
    'gateNet': sorted(gate_nets),
    'ercErrors': errors,
    'ercWarningCount': len([e for e in erc if e.get('type') == 'warn']),
    'ercPass': not errors,
    'onlineSaveReopen': verify.get('expectedCounts'),
    'u3': verify.get('u3') or (verify.get('pages', {}).get('P21', {}).get('U3')),
    'pass': all(checks.values()) and not errors,
}
(root / out_name).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(result, ensure_ascii=False, indent=2))
