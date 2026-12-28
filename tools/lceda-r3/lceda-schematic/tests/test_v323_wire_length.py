#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v323_wire_length.py — v3.28.2-review: the pre-collision model includes WIRE LENGTH.

  * textmodel.wire_issues(plan): every wire segment (full length) vs label-text boxes and part bodies
  * validate reports them as non-blocking warnings (collisions optional per user decision)
  * autoplace.footprint includes wires attached to the part's pins; move_wires=True shifts them with the part
"""
import copy
import json
import os
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
sys.path.insert(0, CANON)
from lib import textmodel, plancheck, autoplace  # noqa: E402

RESULTS = []
PLAN = json.load(open(os.path.join(TESTS, 'fixtures', 'frame', 'boost-plan-rc16-corrected.json'), encoding='utf-8'))


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''), flush=True)


def main():
    p = copy.deepcopy(PLAN)
    boxes = []
    for i, l in enumerate(p['labels']):
        b, info = textmodel.label_text_box(p, l)
        if b:
            boxes.append((i, l, b))
    li, lab, box = boxes[0]
    cx = (box[0] + box[2]) / 2.0; cy = (box[1] + box[3]) / 2.0
    p['wires'] = [{'net': 'GND', 'pts': [cx - 40, cy - 20, cx + 40, cy + 20]}]
    p['meta'].pop('autoplace', None)
    p['meta']['planHash'] = plancheck.plan_hash(p)
    wi = textmodel.wire_issues(p)
    check('W1. a wire passing through a label text box -> WIRE_TEXT_OVERLAP (wire length is now in the precheck)',
          any(x['code'] == 'WIRE_TEXT_OVERLAP' for x in wi), str([x['message'][:90] for x in wi[:2]]))
    iss, st = plancheck.validate_plan(p)
    codes = [i['code'] for i in iss]
    check('W2. wire/text collisions are REPORTED but NOT blocking: wireCollisionWarnings>=1 and no WIRE_TEXT_OVERLAP issue in validate',
          st.get('wireCollisionWarnings', 0) >= 1 and 'WIRE_TEXT_OVERLAP' not in codes, 'warn=%s codes=%s' % (st.get('wireCollisionWarnings'), sorted(set(codes))[:5]))
    body = None
    for ref, r in p['bodies'].items():
        body = (ref, r); break
    ref, r = body
    bx = (r[0] + r[2]) / 2.0; by = (r[1] + r[3]) / 2.0
    p2 = copy.deepcopy(PLAN); p2['wires'] = [{'net': 'X', 'pts': [bx - 60, by, bx + 60, by]}]; p2['meta'].pop('autoplace', None)
    wi2 = textmodel.wire_issues(p2)
    check('W3. a wire running through a body -> WIRE_BODY_OVERLAP', any(x['code'] == 'WIRE_BODY_OVERLAP' for x in wi2), str([x['message'][:90] for x in wi2[:2]]))

    base = copy.deepcopy(PLAN); base['wires'] = []; base['meta'].pop('autoplace', None)
    fp0 = autoplace.footprint(base, 'J1')
    pinname = list(base['pins']['J1'].keys())[0]
    xy = base['pins']['J1'][pinname]
    net = base['targetNetlist'].get('J1.' + pinname, '') or ''
    base['wires'] = [{'net': net, 'pts': [xy[0], xy[1], xy[0], xy[1] + 80]}]
    for rb in base['batches']['route']:
        if rb['name'] == 'USB_IN':
            rb['wires'] = [0]
    fp1 = autoplace.footprint(base, 'J1')
    check('W4. autoplace.footprint includes a pin-attached wire (bbox grows to cover the 80-long wire)',
          fp1 and fp1[3] >= xy[1] + 80 - 1 and fp1[3] >= (fp0[3] if fp0 else -1e9) + 70,
          'fp0=%s fp1=%s' % ([round(v) for v in fp0] if fp0 else fp0, [round(v) for v in fp1] if fp1 else fp1))
    base['meta']['planHash'] = plancheck.plan_hash(base)
    np1, rep1 = autoplace.autoplace(base, move_wires=False)
    check('W5. without move_wires a plan with wires is still BLOCKED (wires not silently moved)', np1 is None and 'WIRES_PRESENT' in (rep1.get('blockedReason') or ''), (rep1.get('blockedReason') or '')[:80])
    np2, rep2 = autoplace.autoplace(base, move_wires=True)
    okmove = np2 is not None and rep2.get('status') == 'PLACED'
    if okmove:
        w0 = np2['wires'][0]['pts']
        j1pin = np2['pins']['J1'][pinname]
        okmove = abs(w0[0] - j1pin[0]) <= 0.6 and abs(w0[1] - j1pin[1]) <= 0.6 and abs(w0[3] - w0[1] - 80) <= 0.6
    check('W6. move_wires=True: the pin-attached wire is shifted together with its part (endpoint still on the pin; length kept)', okmove, rep2.get('blockedReason', '')[:80])
    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v323_wire_length (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    try:
        json.dump({'suite': 'test_v323_wire_length.py', 'version': 'v3.28.2-review', 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(ROOT, 'logs', 'test_v323_wire_length-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
