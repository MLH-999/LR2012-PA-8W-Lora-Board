import json
import re
import sys
from pathlib import Path

path = Path(sys.argv[1] if len(sys.argv) > 1 else 'p22_after_k8_geometry_fixed.net')
text = path.read_text(encoding='utf-8', errors='replace')
nets = {}
for block in re.findall(r'(?ms)^\(\s*\r?\n(.*?)^\)', text):
    lines = [line.strip() for line in block.splitlines() if line.strip()]
    if not lines:
        continue
    name = lines[0]
    pins = [line.split()[0] for line in lines[1:] if re.match(r'^[A-Za-z]+\d*-\S+', line)]
    nets[name] = pins

selected = {}
for name, pins in nets.items():
    if name in {'PA_IN', 'PA_OUT', 'PA_EN', 'DIO7', '3V6', 'VR_PA', 'GND'} or any(
        p.startswith(('C40-', 'C41-', 'C42-', 'L20-', 'R22-', 'R23-', 'R24-', 'Q1-1', 'C49-', 'C50-', 'C51-', 'C11-', 'R3-'))
        for p in pins
    ):
        selected[name] = pins
print(json.dumps(selected, ensure_ascii=False, indent=2))

checks = {
    'PA_IN crosses P21/P22': all(any(p.startswith(prefix) for p in nets.get('PA_IN', [])) for prefix in ['L14-2', 'C10-2', 'L5-2', 'C40-']),
    'L21 deleted': not any(any(p.startswith('L21-') for p in pins) for pins in nets.values()),
    'PA_EN has three new caps': all(any(p.startswith(d + '-') for p in nets.get('PA_EN', [])) for d in ['C49', 'C50', 'C51']),
    'PA_EN includes Q3 drain and R23': all(p in nets.get('PA_EN', []) for p in ['Q3-3', 'R23-1']),
    'VR_PA includes C11': 'C11-2' in nets.get('VR_PA', []) and 'U3-1' in nets.get('VR_PA', []),
    'C11 ground': any('C11-1' in pins for name, pins in nets.items() if name == 'GND'),
    'C11 removed from RF node': not any('C11-2' in pins and 'L2-1' in pins for pins in nets.values()),
    'R3 not shorted': not any('R3-1' in pins and 'R3-2' in pins for pins in nets.values()),
}
print('CHECKS')
print(json.dumps(checks, ensure_ascii=False, indent=2))
if not all(checks.values()):
    sys.exit(2)
