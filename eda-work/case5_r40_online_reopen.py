from pathlib import Path
from collections import defaultdict
import json
import eda_local

root = Path(__file__).resolve().parents[1]
eda_local.SID = '8f20ba5d-ebef-4d7d-a957-d5e912248795'
result = eda_local.run(code_file=str(root / 'eda-work' / 'case5_r37_online_reopen.js'), timeout='300000')
netlist = result.pop('netlist')
(root / 'eda-work' / 'case5_r40_online_reopen.net').write_text(netlist, encoding='utf-8', newline='')
(root / 'eda-work' / 'case5_r40_online_reopen.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')

page_compare = {}
for name in result['before']:
    before = {k: v for k, v in result['before'][name].items() if k != 'tab'}
    after = {k: v for k, v in result['after'][name].items() if k != 'tab'}
    page_compare[name] = {
        'pass': before == after,
        'beforeParts': len(before['parts']),
        'afterParts': len(after['parts']),
        'beforeNetflags': len(before['netflags']),
        'afterNetflags': len(after['netflags']),
        'beforeWires': len(before['wires']),
        'afterWires': len(after['wires']),
    }

p5 = result['after']['P5_MODULES']
origin_groups = defaultdict(list)
for part in p5['parts']:
    origin_groups[(part.get('x'), part.get('y'))].append(part.get('designator'))
part_origin_collisions = [{'x': k[0], 'y': k[1], 'designators': v} for k, v in origin_groups.items() if len(v) > 1]
flag_groups = defaultdict(list)
for flag in p5['netflags']:
    flag_groups[(flag.get('x'), flag.get('y'))].append(flag.get('net'))
flag_origin_collisions = [{'x': k[0], 'y': k[1], 'nets': v} for k, v in flag_groups.items() if len(v) > 1]
part_origins = set(origin_groups)
part_flag_collisions = [{'x': k[0], 'y': k[1], 'designators': origin_groups[k], 'nets': flag_groups[k]} for k in part_origins & flag_groups.keys()]
errors = [e for e in result.get('erc', []) if e.get('type') == 'error']
warnings = [e for e in result.get('erc', []) if e.get('type') != 'error']
audit = {
    'onlineReopenPass': all(v['pass'] for v in page_compare.values()),
    'pageCompare': page_compare,
    'ercErrorCount': len(errors),
    'ercWarningCount': len(warnings),
    'p5PartOriginCollisions': part_origin_collisions,
    'p5NetflagOriginCollisions': flag_origin_collisions,
    'p5PartNetflagOriginCollisions': part_flag_collisions,
    'p5CoordinateCheckPass': not part_origin_collisions and not flag_origin_collisions and not part_flag_collisions,
    'netlist': 'eda-work/case5_r40_online_reopen.net',
}
(root / 'eda-work' / 'case5_r40_online_reopen_audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(audit, ensure_ascii=False, indent=2))
if not audit['onlineReopenPass'] or errors:
    raise SystemExit(1)
