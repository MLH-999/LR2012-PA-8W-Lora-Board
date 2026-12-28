#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""RC16 layout hardening: bounded rows, capacity failure and mandatory executor preflight."""
import copy
import json
import os
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
sys.path.insert(0, CANON)
from lib import autoplace, plancheck  # noqa: E402
from run_eda import prepare_effective_plan  # noqa: E402

RESULTS = []
PLAN = json.load(open(os.path.join(TESTS, 'fixtures', 'frame', 'boost-plan-measured-A4.json'), encoding='utf-8'))


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''), flush=True)


def wireless(plan):
    p = copy.deepcopy(plan)
    p['wires'] = []
    for rb in p['batches']['route']:
        rb['wires'] = []
    p.setdefault('meta', {}).pop('autoplace', None)
    p['meta']['planHash'] = plancheck.plan_hash(p)
    return p


def main():
    p0 = wireless(PLAN)
    np, rep = autoplace.autoplace(p0, gap=30, max_row_width=400)
    check('L1. narrow max_row_width still produces a valid placed plan', np is not None and rep['status'] == 'PLACED', rep.get('blockedReason', ''))
    if np is not None:
        rows = {}
        for ref, p in rep['placements'].items():
            key = (p['region'], p['bbox'][1])
            rows.setdefault(key, []).append(p['bbox'])
        widths = [max(b[2] for b in bs) - min(b[0] for b in bs) for bs in rows.values()]
        check('L2. multiple shelf rows are used instead of one unlimited horizontal row', len(rows) >= 2, 'rows=%d widths=%s' % (len(rows), [round(w, 1) for w in widths]))
        check('L3. every row width <= max_row_width=400', all(w <= 400.01 for w in widths), str([round(w, 1) for w in widths]))
        check('L4. post-layout full validation remains clean', plancheck.validate_plan(np)[0] == [], str(sorted(set(i['code'] for i in plancheck.validate_plan(np)[0]))[:4]))
        ko = np['keepouts'][0]['rect']
        check('L5. TITLE_BLOCK remains bottom-right in API coordinates and no body intersects it',
              ko[1] < np['pageBounds'][1] + 1 and all(not (min(np['bodies'][q['ref']][2], ko[2]) - max(np['bodies'][q['ref']][0], ko[0]) > 0.01 and min(np['bodies'][q['ref']][3], ko[3]) - max(np['bodies'][q['ref']][1], ko[1]) > 0.01) for q in np['parts']), str(ko))
    np2, rep2 = autoplace.autoplace(p0, gap=30, max_row_width=100)
    check('L6. impossible capacity fails closed as PAGE_CAPACITY_EXCEEDED', np2 is None and rep2.get('errorCode') == 'PAGE_CAPACITY_EXCEEDED', rep2.get('blockedReason', ''))

    # Simulate an LLM-authored single-row plan that never called plan_tool autoplace.
    for i, q in enumerate(p0['parts']):
        dx = 40 + i * 120 - q['x']
        dy = 700 - q['y']
        q['x'] += dx; q['y'] += dy
        for pn in p0['pins'][q['ref']]:
            p0['pins'][q['ref']][pn] = [p0['pins'][q['ref']][pn][0] + dx, p0['pins'][q['ref']][pn][1] + dy]
        b = p0['bodies'][q['ref']]
        p0['bodies'][q['ref']] = [b[0] + dx, b[1] + dy, b[2] + dx, b[3] + dy]
    p0['meta']['planHash'] = plancheck.plan_hash(p0)
    effective, prep = prepare_effective_plan(p0, {'autoPlace': True, 'autoPlaceMaxRowWidth': 400})
    check('L7. run_eda preflight automatically repairs a bypassed LLM layout before EDA writes', effective is not None and prep and prep['status'] == 'PLACED', str((prep or {}).get('blockedReason', '')))
    check('L8. executor effective plan carries autoplace evidence and a new hash', effective and effective['meta']['autoplace']['status'] == 'PLACED' and effective['meta']['planHash'] != p0['meta']['planHash'])
    manual, mrep = prepare_effective_plan(p0, {'autoPlace': False})
    check('L9. explicit config opt-out preserves manual plan (no hidden movement)', manual is p0 and mrep is None)
    wired = copy.deepcopy(p0)
    wired['wires'] = [{'net': 'GND', 'pts': [100, 100, 100, 110]}]
    preserved, wrep = prepare_effective_plan(wired, {'autoPlace': True})
    check('L10. preflight never silently moves existing wires', preserved is wired and wrep is None)

    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v3161_layout_preflight: %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    os.makedirs(os.path.join(ROOT, 'logs'), exist_ok=True)
    json.dump({'suite': 'test_v3161_layout_preflight.py', 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
               'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
              open(os.path.join(ROOT, 'logs', 'test_v3161_layout_preflight-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
