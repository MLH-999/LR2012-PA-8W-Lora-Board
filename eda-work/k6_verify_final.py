import json
from pathlib import Path

from k6_parse_netlist import parse

nets = parse('p22_netlist_final.net')
expected = {
    'PA_IN': ['L5-2', 'C10-2', 'L14-2', 'C40-2'],
    'PA_OUT': ['U4-11', 'C48-2', 'C43-1'],
    'PA_EN': ['Q3-3', 'R23-1'],
    'DIO7': ['U3-11', 'R1-2', 'J2-6', 'R20-1'],
    '3V6': ['J2-2', 'L23-1', 'C45-2', 'C47-2', 'C44-2'],
    'P3V3': ['U3-17', 'U4-8', 'U4-9', 'R4-2', 'C13-2', 'C15-2', 'J1-2', 'C14-2', 'Q3-2', 'R26-1'],
    'input_series_1': ['C40-1', 'L20-1'],
    'input_series_2': ['L20-2', 'C42-1'],
    'input_shunt': ['C42-2', 'C41-1', 'L21-1'],
    'bias_midpoint': ['L21-2', 'R22-1', 'R23-2', 'R24-1'],
    'Q1_gate': ['R22-2', 'Q1-1'],
    '8050_base': ['R20-2', 'R21-1', 'T1-1'],
    '2301P_gate': ['T1-3', 'Q3-1', 'R25-1', 'R26-2'],
    'Q1_drain': ['L22-1', 'L23-2', 'C46-1', 'Q1-3'],
    'output_series': ['L22-2', 'C48-1'],
}
checks = {}
failures = []
for label, pins in expected.items():
    wanted = sorted(pins)
    if label in nets:
        actual_net = label
        actual = sorted(nets[label])
    else:
        matches = [(net, sorted(values)) for net, values in nets.items() if sorted(values) == wanted]
        actual_net, actual = matches[0] if len(matches) == 1 else (None, [])
    ok = actual == wanted
    checks[label] = {'ok': ok, 'actualNet': actual_net, 'pins': actual}
    if not ok:
        failures.append(label)

p22_prefixes = tuple(f'{prefix}{number}-' for prefix, numbers in {
    'C': range(40, 49), 'L': range(20, 24), 'R': range(20, 27)
}.items() for number in numbers) + ('Q1-', 'Q3-', 'T1-')
expected_ground = sorted([
    'C41-2', 'R24-2', 'R21-2', 'T1-2', 'R25-2', 'C45-1',
    'C47-1', 'C46-2', 'Q1-2', 'C43-2', 'C44-1',
])
actual_ground = sorted(pin for pin in nets.get('GND', []) if pin.startswith(p22_prefixes))
checks['GND_PA'] = {'ok': actual_ground == expected_ground, 'actualNet': 'GND', 'pins': actual_ground}
if actual_ground != expected_ground:
    failures.append('GND_PA')
actual_p22_pins = sorted(pin for values in nets.values() for pin in values if pin.startswith(p22_prefixes))
expected_p22_pins = sorted(set(expected_ground + [pin for values in expected.values() for pin in values if pin.startswith(p22_prefixes)]))
if actual_p22_pins != expected_p22_pins:
    failures.append('P22_all_49_pins')

p21 = json.loads(Path('p21_v4_compare.json').read_text(encoding='utf-8'))
if p21['mismatches'] or p21['unmatchedActualNets']:
    failures.append('P21_v4')

result = {
    'pass': not failures,
    'failures': failures,
    'p21V4': p21,
    'p22PinCount': len(actual_p22_pins),
    'checks': checks,
}
Path('k6_final_netlist_verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(result, ensure_ascii=False, indent=2))
raise SystemExit(0 if not failures else 1)
