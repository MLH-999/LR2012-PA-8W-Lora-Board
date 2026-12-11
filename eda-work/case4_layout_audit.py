import json
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
snapshot = json.loads((ROOT / 'case4_r11_layout_snapshot.json').read_text(encoding='utf-8'))
initial = json.loads((ROOT / 'case4_r3_layout_geometry.json').read_text(encoding='utf-8'))
halfhole_source = json.loads((ROOT / 'case4_r2_halfhole_pads.json').read_text(encoding='utf-8'))
placement_files = [
    'case4_r4_key_layout.json', 'case4_r5_stage1_rf_layout.json',
    'case4_r6_stage2_rf_layout.json', 'case4_r7_rf_spacing_refine.json',
    'case4_r8_power_control_layout.json', 'case4_r9_final_spacing.json',
    'case4_r10_micro_spacing.json', 'case4_r12_0402_clearance.json',
    'case4_r13_c2_l3_spacing.json', 'case4_r14_l3_l5_spacing.json',
    'case4_r15_c40_spacing.json', 'case4_r16_group_clearance.json'
]
components = {c['designator']: c for c in snapshot['components']}

requested = {}
for name in placement_files:
    data = json.loads((ROOT / name).read_text(encoding='utf-8'))
    for c in data['readback']:
        requested[c.get('ref') or c.get('designator')] = c['requested']
placement_mismatches = []
for ref, req in sorted(requested.items()):
    c = components.get(ref)
    if not c:
        placement_mismatches.append({'ref': ref, 'error': 'missing'})
        continue
    actual = [c['xMil'] * 0.0254, c['yMil'] * 0.0254, c['rotation'] % 360]
    expected = [req[0], req[1], req[2] % 360]
    if any(abs(a - e) > 0.006 for a, e in zip(actual[:2], expected[:2])) or abs(actual[2] - expected[2]) > 0.01:
        placement_mismatches.append({'ref': ref, 'expected': expected, 'actual': actual})
missing_placement_records = sorted(set(components) - set(requested))

initial_pins = {
    (c['designator'], str(p['number'])): p['net']
    for c in initial['components'] for p in c['pins']
}
current_pins = {
    (c['designator'], str(p['number'])): p['net']
    for c in snapshot['components'] for p in c['pins']
}
net_mismatches = [
    {'node': f'{ref}.{pin}', 'importedNet': initial_pins.get((ref, pin)), 'currentNet': net}
    for (ref, pin), net in sorted(current_pins.items())
    if initial_pins.get((ref, pin)) != net
]

nets = defaultdict(list)
for c in snapshot['components']:
    for p in c['pins']:
        nets[p['net']].append(f"{c['designator']}.{p['number']}")
for p in snapshot['halfHoles']:
    if not p.get('missing'):
        nets[p['net']].append(p['number'].replace('J', 'J', 1))
critical_expected = {
    'PA_OUT': {'C43.1', 'C48.2', 'C56.1'},
    '$22N49': {'Q1.3', 'L22.1'},
    '$22N76': {'L22.2', 'C48.1'},
    '$23N75': {'C56.2', 'L30.1'},
    '$23N76': {'L30.2', 'Q_PA2.1'},
    '$23N62': {'Q_PA2.3', 'L31.1'},
    '$23N63': {'L31.2', 'C62.1'},
    'PA2_OUT': {'C62.2', 'U4.11'},
    '$21N109': {'U4.2', 'J_ANT.2', 'J31'},
}
critical_nets = {}
for net, required in critical_expected.items():
    actual = set(nets.get(net, []))
    critical_nets[net] = {
        'actual': sorted(actual), 'requiredSubset': sorted(required),
        'pass': required.issubset(actual)
    }

halfhole_errors = []
expected_by_id = dict(zip(halfhole_source['createdIds'], halfhole_source['requested']))
for p in snapshot['halfHoles']:
    exp = expected_by_id.get(p['id'])
    if not exp or p.get('missing'):
        halfhole_errors.append({'id': p['id'], 'error': 'missing or unexpected ID'})
        continue
    actual_number = p['number'].replace('-', '')
    expected_number = exp['number'].replace('-', '')
    pad = p['pad']
    hole = p['hole']
    checks = {
        'number': actual_number == expected_number,
        'net': p['net'] == exp['net'],
        'x': abs(p['xMil'] * 0.0254 - exp['xMm']) <= 0.006,
        'y': abs(p['yMil'] * 0.0254 - exp['yMm']) <= 0.006,
        'padDiameter': pad and pad[0] == 'ELLIPSE' and abs(pad[1] * 0.0254 - 1.0) <= 0.006 and abs(pad[2] * 0.0254 - 1.0) <= 0.006,
        'holeDiameter': hole and hole[0] == 'ROUND' and abs(hole[1] * 0.0254 - 0.65) <= 0.006,
        'metallization': p['metallization'] is True,
        'layer': p['layer'] == 12,
    }
    if not all(checks.values()):
        halfhole_errors.append({'id': p['id'], 'expected': exp, 'actual': p, 'checks': checks})

# Exact minimum distance between oriented rectangular SMD pads.
def corners(pin):
    x, y = pin['xMil'], pin['yMil']
    w, h = pin['pad'][1], pin['pad'][2]
    a = math.radians(pin.get('rotation') or 0)
    ca, sa = math.cos(a), math.sin(a)
    return [(x + u * w / 2 * ca - v * h / 2 * sa,
             y + u * w / 2 * sa + v * h / 2 * ca)
            for u, v in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]

def intersects(a, b):
    for poly in (a, b):
        for i in range(4):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % 4]
            nx, ny = -(y2 - y1), x2 - x1
            pa = [x * nx + y * ny for x, y in a]
            pb = [x * nx + y * ny for x, y in b]
            if max(pa) < min(pb) or max(pb) < min(pa):
                return False
    return True

def point_segment(p, a, b):
    px, py = p; ax, ay = a; bx, by = b
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))

def polygon_distance(a, b):
    if intersects(a, b):
        return 0.0
    distances = []
    for poly, other in ((a, b), (b, a)):
        for p in poly:
            for i in range(4):
                distances.append(point_segment(p, other[i], other[(i + 1) % 4]))
    return min(distances)

def is_0402(c):
    name = c['footprint']['name']
    return name in {'C0402', 'R0402', 'L0402'} or 'L1.0-W0.5' in name

all_components = snapshot['components']
small = [c for c in all_components if is_0402(c)]
clearances = []
for i, a in enumerate(all_components):
    for b in all_components[i + 1:]:
        if not (is_0402(a) or is_0402(b)):
            continue
        best = None
        for pa in a['pins']:
            if pa['pad'][0] != 'RECT':
                continue
            for pb in b['pins']:
                if pb['pad'][0] != 'RECT' or pa['layer'] != pb['layer']:
                    continue
                distance = polygon_distance(corners(pa), corners(pb)) * 0.0254
                if best is None or distance < best:
                    best = distance
        if best is not None:
            clearances.append({'a': a['designator'], 'b': b['designator'], 'padClearanceMm': best})
clearances.sort(key=lambda x: x['padClearanceMm'])
violations = [x for x in clearances if x['padClearanceMm'] < 0.5 - 1e-7]

result = {
    'componentCount': snapshot['componentCount'],
    'duplicateDesignators': snapshot['duplicateDesignators'],
    'missingFootprint': snapshot['missingFootprint'],
    'outsideBoard': snapshot['outsideBoard'],
    'placementRecords': len(requested),
    'missingPlacementRecords': missing_placement_records,
    'placementMismatches': placement_mismatches,
    'netMismatchesFromImport': net_mismatches,
    'criticalNets': critical_nets,
    'halfHoleCount': len(snapshot['halfHoles']),
    'halfHoleErrors': halfhole_errors,
    'checked0402LikeComponents': len(small),
    'minimum0402PadClearanceMm': clearances[0] if clearances else None,
    'tenSmallest0402PadClearances': clearances[:10],
    'clearanceViolationsBelow0_5Mm': violations,
    'trackCount': snapshot['trackCount'],
    'viaCount': snapshot['viaCount'],
}
result['pass'] = all([
    result['componentCount'] == 88,
    not result['duplicateDesignators'], not result['missingFootprint'], not result['outsideBoard'],
    not result['missingPlacementRecords'], not result['placementMismatches'],
    not result['netMismatchesFromImport'], not result['halfHoleErrors'], result['halfHoleCount'] == 20,
    all(x['pass'] for x in critical_nets.values()), not violations,
    result['trackCount'] == 0, result['viaCount'] == 0,
])
(ROOT / 'case4_r11_layout_audit.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(result, ensure_ascii=False, indent=2))
