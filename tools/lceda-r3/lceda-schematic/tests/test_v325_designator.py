#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v325_designator.py — v3.28.2-review: DESIGNATOR_NONSTANDARD + plan_tool rename-designators."""
import copy
import json
import os
import subprocess
import sys
import tempfile

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
sys.path.insert(0, CANON)
sys.path.insert(0, TESTS)
from lib import plancheck  # noqa: E402
import plan_tool  # noqa: E402

RESULTS = []
FIX = os.path.join(TESTS, 'fixtures', 'frame', 'boost-plan-rc16-corrected.json')
PLAN = json.load(open(FIX, encoding='utf-8'))


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''), flush=True)


def synth_invalid(plan):
    """Build an invalid-but-consistent plan: rename R1->RA and R2->RB everywhere using the same helper."""
    return plan_tool._apply_designator_rename(plan, {'R1': 'RA', 'R2': 'RB'})


def main():
    # ---- validation rule
    ok_refs = ['R1', 'C3', 'BT1', 'TP2', 'U1', 'Q1', 'J1', 'F1', 'L1', 'D2', 'LED1', 'SW1']
    bad_refs = ['RA', 'RB', 'Rb', 'RST', 'Rf', 'R', 'R1A']
    check('D1. standard designators accepted (R1, C3, BT1, TP2, U1, Q1, J1, F1, L1, D2 ...)',
          all(plancheck.designator_problem(r) is None for r in ok_refs), str([r for r in ok_refs if plancheck.designator_problem(r)]))
    check('D2. non-standard designators rejected: RA, RB, Rb, RST, Rf, R, R1A',
          all(plancheck.designator_problem(r) and plancheck.designator_problem(r)[0] == 'DESIGNATOR_NONSTANDARD' for r in bad_refs), str(bad_refs))

    p = json.loads(json.dumps(PLAN)); p = synth_invalid(p); p['meta']['planHash'] = plancheck.plan_hash(p)
    iss, _ = plancheck.validate_plan(p)
    dn = [i for i in iss if i['code'] == 'DESIGNATOR_NONSTANDARD']
    check('D3. a plan with RA/RB fails validate with DESIGNATOR_NONSTANDARD (2 parts) and is BLOCKED (not generatable)',
          len(dn) == 2 and 'BLOCKED' in dn[0]['message'] and 'rename-designators' in (dn[0].get('fix') or ''), str([(i['path'], i['message'][:80]) for i in dn]))
    clean, _ = plancheck.validate_plan(PLAN)
    check('D4. boost fixture after rename: validate 0 issues (all standard designators)', clean == [], str(sorted(set(i['code'] for i in clean))[:4]))

    # ---- rename mapping: RA -> R8, RB -> R9 when R1..R7 exist
    small = {'parts': [{'ref': 'R%d' % i} for i in range(1, 8)] + [{'ref': 'RA'}, {'ref': 'RB'}, {'ref': 'RST'}, {'ref': 'Rf'}]}
    mp = plan_tool._rename_designators_map(small)
    check('D5. rename mapping: RA->R8, RB->R9 (next numbers after R1..R7); RST/Rf also mapped to R-series',
          mp.get('RA') == 'R8' and mp.get('RB') == 'R9' and all(v.startswith('R') and v[1:].isdigit() for v in mp.values()), str(mp))

    # ---- end-to-end rename via CLI: RA/RB plan -> renamed, all references synced
    tmp = tempfile.mkdtemp(prefix='v325_designator_')
    pin = os.path.join(tmp, 'bad.json'); pout = os.path.join(tmp, 'fixed.json')
    json.dump(p, open(pin, 'w', encoding='utf-8'), ensure_ascii=False)
    r = subprocess.run([sys.executable, '-X', 'utf8', 'plan_tool.py', 'rename-designators', '--plan', pin, '--out', pout], cwd=CANON, capture_output=True, text=True, timeout=120)
    out = json.load(open(pout, encoding='utf-8')) if os.path.exists(pout) else {}
    mapping = {}
    try:
        mapping = json.loads(r.stdout)['mapping']
    except Exception:
        pass
    newrefs = {q['ref'] for q in out.get('parts', [])}
    check('D6. CLI rename-designators: RA/RB renamed to standard refs and validate is clean afterwards',
          r.returncode == 0 and 'RA' not in newrefs and 'RB' not in newrefs and plancheck.validate_plan(out)[0] == [], (r.stdout or r.stderr or '')[:160])
    oldnl = p['targetNetlist']; newnl = out.get('targetNetlist', {})
    def remap(k):
        a, b = k.split('.', 1); return mapping.get(a, a) + '.' + b
    check('D7. targetNetlist keys/values synced (same nets under the renamed refs)',
          {remap(k): v for k, v in oldnl.items()} == newnl, 'old %d new %d' % (len(oldnl), len(newnl)))
    check('D8. labels/pins/bodies/pinRot/pinNames/nc/blocks/batches refs all renamed consistently',
          all(l['ref'] not in ('RA', 'RB') for l in out['labels']) and all(k not in ('RA', 'RB') for k in out['pins'])
          and all(k not in ('RA', 'RB') for k in out['bodies']) and all(k.split('.')[0] not in ('RA', 'RB') for k in out['pinRot'])
          and all(k not in ('RA', 'RB') for k in out.get('pinNames', {})) and all(x.split('.')[0] not in ('RA', 'RB') for x in out['nc'])
          and all(x not in ('RA', 'RB') for b in out['blocks'] for x in b.get('refs', []))
          and all(x not in ('RA', 'RB') for b in out['batches']['place'] for x in b.get('refs', [])))
    check('D9. planHash recomputed; counts unchanged (parts/labels/wires/targetNetlist)',
          out['meta']['planHash'] == plancheck.plan_hash(out) and len(out['labels']) == len(p['labels']) and len(out['wires']) == len(p['wires']), out['meta']['planHash'][:16])
    # nothing-to-rename is a no-op
    r2 = subprocess.run([sys.executable, '-X', 'utf8', 'plan_tool.py', 'rename-designators', '--plan', pout, '--out', os.path.join(tmp, 'noop.json')], cwd=CANON, capture_output=True, text=True, timeout=120)
    check('D10. a valid plan -> NOTHING_TO_RENAME (no-op, exit 0)', r2.returncode == 0 and 'NOTHING_TO_RENAME' in (r2.stdout or ''), (r2.stdout or '')[:100])
    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v325_designator (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    try:
        json.dump({'suite': 'test_v325_designator.py', 'version': 'v3.28.2-review', 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(ROOT, 'logs', 'test_v325_designator-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
