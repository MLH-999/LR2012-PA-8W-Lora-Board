#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v37_autoplace.py — v3.28.2-review: deterministic pre-routing auto-placement inside the measured safe area."""
import copy
import json
import os
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
sys.path.insert(0, CANON)
from lib import plancheck, frame, autoplace  # noqa: E402

RESULTS = []
FIX = os.path.join(TESTS, 'fixtures', 'frame')
PLAN = json.load(open(os.path.join(FIX, 'boost-plan-measured-A4.json'), encoding='utf-8'))


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''), flush=True)


def wireless(p):
    p = copy.deepcopy(p); p['wires'] = []
    for rb in p['batches']['route']:
        rb['wires'] = []
    # perturb J1 by +5 so autoplace must produce a different layout/hash than the fixture
    jq = [q for q in p['parts'] if q['ref'] == 'J1'][0]
    jq['x'] += 5; jq['y'] += 5
    for pn in p['pins']['J1']:
        p['pins']['J1'][pn] = [p['pins']['J1'][pn][0] + 5, p['pins']['J1'][pn][1] + 5]
    b = p['bodies']['J1']; p['bodies']['J1'] = [b[0] + 5, b[1] + 5, b[2] + 5, b[3] + 5]
    p['meta']['planHash'] = plancheck.plan_hash(p)
    return p


def main():
    p0 = wireless(PLAN)
    np, rep = autoplace.autoplace(p0, gap=30)
    check('W1. autoplace on a wire-less 19-part boost plan -> PLACED, validate 0 issues, new planHash', rep['status'] == 'PLACED' and np is not None
          and rep['validationIssues'] == 0 and np['meta']['planHash'] == plancheck.plan_hash(np) and np['meta']['planHash'] != p0['meta']['planHash'],
          str(rep.get('blockedReason', ''))[:120])
    if np is None:
        print('==== test_v37_autoplace: 1 PASS', len(RESULTS) - 1, 'FAIL ===='); sys.exit(1)
    pb = np['pageBounds']; kos = [k['rect'] for k in np['keepouts']]
    bad = []
    for q in np['parts']:
        b = np['bodies'][q['ref']]
        if not (b[0] >= pb[0] and b[1] >= pb[1] and b[2] <= pb[2] and b[3] <= pb[3]):
            bad.append('out ' + q['ref'])
        for k in kos:
            if min(b[2], k[2]) - max(b[0], k[0]) > 0.01 and min(b[3], k[3]) - max(b[1], k[1]) > 0.01:
                bad.append('keepout ' + q['ref'])
    check('W2. all 19 part bodies inside the measured pageBounds and clear of the TITLE_BLOCK keepout', not bad, str(bad[:5]))
    # footprints (body + pins + label leads + label text boxes) have >= gap separation
    fps = {q['ref']: autoplace.footprint(np, q['ref']) for q in np['parts']}
    ming = 1e9
    for i, a in enumerate(fps):
        for b in list(fps)[i + 1:]:
            A = fps[a]; B = fps[b]
            dx = max(A[0] - B[2], B[0] - A[2], 0.0); dy = max(A[1] - B[3], B[1] - A[3], 0.0)
            ming = min(ming, max(dx, dy) if (dx < 1e-9 or dy < 1e-9) else (dx * dx + dy * dy) ** 0.5)
    check('W3. footprint separation (bodies+pins+label leads+label text) >= gap 30 everywhere', ming >= 30 - 1e-6, 'min=%.1f' % ming)
    check('W4. no body overlaps at all (BODY-BODY) and full validate clean', plancheck.validate_plan(np)[0] == [], str(sorted(set(i['code'] for i in plancheck.validate_plan(np)[0]))[:5]))
    PW = copy.deepcopy(p0); PW['wires'] = [{'net': 'GND', 'pts': [100, 100, 100, 110], 'batch': 'USB_IN'}]; PW['batches']['route'][0]['wires'] = [0]; PW['meta']['planHash'] = plancheck.plan_hash(PW)
    np2, rep2 = autoplace.autoplace(PW, gap=30)
    check('W5. plan WITH wires -> BLOCKED (wires are not silently moved); autoplace must run before routing', np2 is None and 'WIRES_PRESENT' in rep2.get('blockedReason', ''), rep2.get('blockedReason'))
    np3, rep3 = autoplace.autoplace(p0, gap=900)
    check('W6. impossible gap -> BLOCKED (no force placement / no deletion)', np3 is None and rep3['status'] == 'BLOCKED', str(rep3.get('blockedReason'))[:100])
    print('\n==== test_v37_autoplace (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS), sum(1 for r in RESULTS if not r[1])))
    sys.exit(0 if all(r[1] for r in RESULTS) else 1)


if __name__ == '__main__':
    main()
