#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v316_elecaudit.py — v3.28.2-review: electrical-semantic audit using pinName (kimi3.1pro feedback).

Covers: POSSIBLE_DEVICE_SHORT (2-pin same net), LED A/K polarity (reversed vs correct), TVS clamp
orientation, rectifier (SS34) reversed detection + corrected plan passes, gate acceptance split.
"""
import json
import os
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
sys.path.insert(0, CANON)
from lib import elecaudit, plancheck, gate  # noqa: E402

RESULTS = []


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''), flush=True)


def mk(parts, nets, pin_names, nc=None, labels=None):
    return {'parts': parts, 'targetNetlist': nets, 'pinNames': pin_names, 'nc': nc or [], 'labels': labels or []}


LED_OK = mk(
    [{'ref': 'R1', 'value': '1k'}, {'ref': 'D2', 'value': 'LED RED'}, {'ref': 'U1', 'value': 'TP4056'}],
    {'R1.1': 'VCC', 'R1.2': 'LED_A', 'D2.1': 'LED_A', 'D2.2': 'CHRG', 'U1.1': 'CHRG'},
    {'R1': {'1': '1', '2': '2'}, 'D2': {'1': 'A', '2': 'K'}, 'U1': {'1': 'CHRG'}})
LED_REV = mk(
    [{'ref': 'R1', 'value': '1k'}, {'ref': 'D2', 'value': 'LED RED'}],
    {'R1.1': 'VCC', 'R1.2': 'LED_K', 'D2.1': 'GND', 'D2.2': 'LED_K'},
    {'R1': {'1': '1', '2': '2'}, 'D2': {'1': 'A', '2': 'K'}})
LED_SHORT = mk(
    [{'ref': 'R1', 'value': '1k'}, {'ref': 'D2', 'value': 'LED RED'}],
    {'R1.1': 'VCC', 'R1.2': 'CHRG', 'D2.1': 'CHRG', 'D2.2': 'CHRG'},
    {'R1': {'1': '1', '2': '2'}, 'D2': {'1': 'A', '2': 'K'}})
TVS_OK = mk(
    [{'ref': 'D_TVS_OUT', 'value': 'SMAJ12A'}],
    {'D_TVS_OUT.1': 'VOUT', 'D_TVS_OUT.2': 'GND'},
    {'D_TVS_OUT': {'1': 'C', '2': 'A'}})
TVS_REV = mk(
    [{'ref': 'D_TVS_OUT', 'value': 'SMAJ12A'}],
    {'D_TVS_OUT.1': 'GND', 'D_TVS_OUT.2': 'VOUT'},
    {'D_TVS_OUT': {'1': 'C', '2': 'A'}})
RECT_OK = mk(
    [{'ref': 'D1', 'value': 'SS34'}],
    {'D1.1': 'VOUT', 'D1.2': 'SW'},
    {'D1': {'1': 'K', '2': 'A'}})
RECT_REV = mk(
    [{'ref': 'D1', 'value': 'SS34'}],
    {'D1.1': 'SW', 'D1.2': 'VOUT'},
    {'D1': {'1': 'K', '2': 'A'}})


def main():
    r = elecaudit.audit(LED_OK); check('E1. LED A->LED_A, K->CHRG (sink): PASS, no errors', r['ok'] and not r['errors'], str(r.get('warnings'))[:100])
    r = elecaudit.audit(LED_REV); check('E2. LED reversed (A->GND, K->supply/rail): POLARITY_REVERSED', (not r['ok']) and any(e['code'] == 'POLARITY_REVERSED' for e in r['errors']), str([e['code'] for e in r['errors']]))
    r = elecaudit.audit(LED_SHORT); check('E3. LED both pins on same net: POSSIBLE_DEVICE_SHORT', (not r['ok']) and any(e['code'] == 'POSSIBLE_DEVICE_SHORT' for e in r['errors']), str([e['code'] for e in r['errors']]))
    r = elecaudit.audit(TVS_OK); check('E4. TVS clamp C->VOUT, A->GND: PASS (reverse-biased normal)', r['ok'], str([e['code'] for e in r['errors']]))
    r = elecaudit.audit(TVS_REV); check('E5. TVS clamp reversed (C->GND, A->VOUT): POLARITY_REVERSED', (not r['ok']) and any(e['code'] == 'POLARITY_REVERSED' for e in r['errors']))
    r = elecaudit.audit(RECT_OK); check('E6. SS34 A->SW, K->VOUT: PASS', r['ok'], str([e['code'] for e in r['errors']]))
    r = elecaudit.audit(RECT_REV); check('E7. SS34 reversed (K->SW, A->VOUT): POLARITY_REVERSED (this was the real rc9 bug)', (not r['ok']) and any(e['code'] == 'POLARITY_REVERSED' for e in r['errors']))
    r = elecaudit.audit({'parts': [], 'targetNetlist': {}, 'pinNames': {}}); check('E8. no pinNames -> BLOCKED_NO_PIN_NAMES (cannot claim electrical review)', (not r['ok']) and r['status'] == 'BLOCKED_NO_PIN_NAMES')

    # real rc9 plan: attach pinNames -> D1 flagged; corrected plan passes
    pn = json.load(open(os.path.join(TESTS, 'fixtures', 'frame', 'boost-plan-rc16-corrected.json'), encoding='utf-8'))
    r = elecaudit.audit(pn); check('E9. corrected rc16 plan with real pinNames: elecaudit PASS (D1 K->VOUT, A->SW)', r['ok'], str([e['code'] + ':' + str(e.get('ref')) for e in r['errors']]))
    iss, _ = plancheck.validate_plan(pn); check('E10. corrected rc16 plan validate: 0 issues', iss == [], str(sorted(set(i['code'] for i in iss))[:4]))
    bad = json.loads(json.dumps(pn))
    bad['targetNetlist']['D1.1'] = 'SW'; bad['targetNetlist']['D1.2'] = 'VOUT'
    for l in bad['labels']:
        if l['ref'] == 'D1':
            l['net'] = 'SW' if l['pin'] == '1' else 'VOUT'
    bad['meta']['planHash'] = plancheck.plan_hash(bad)
    iss2, _ = plancheck.validate_plan(bad)
    check('E11. plan with D1 reversed is rejected by validate_plan (POLARITY_REVERSED)', any(i['code'] == 'POLARITY_REVERSED' for i in iss2), str(sorted(set(i['code'] for i in iss2))[:5]))

    # acceptance split present
    F = os.path.join(TESTS, 'fixtures', 'readback', 'f407')
    p2 = json.load(open(os.path.join(CANON, 'plans', 'f407.json'), encoding='utf-8'))
    rb2 = json.load(open(os.path.join(F, 'final_readback.json'), encoding='utf-8'))
    g2 = gate.evaluate(p2, rb2, True, {'final': os.path.join(F, 'shots', '05_final_export.png'), 'all': [os.path.join(F, 'shots', '05_final_export.png')]})
    acc = g2.get('acceptance') or {}
    check('E12. gate result carries split acceptance {DRAWING_PASS, NETLIST_PASS, ELECTRICAL_REVIEW_PASS, VISUAL_PASS}',
          set(['DRAWING_PASS', 'NETLIST_PASS', 'ELECTRICAL_REVIEW_PASS', 'VISUAL_PASS']) <= set(acc) and acc.get('ELECTRICAL_REVIEW_STATUS') == 'BLOCKED_NO_PIN_NAMES', str(acc)[:200])
    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v316_elecaudit (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    try:
        json.dump({'suite': 'test_v316_elecaudit.py', 'version': 'v3.28.2-review', 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(ROOT, 'logs', 'test_v316_elecaudit-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
