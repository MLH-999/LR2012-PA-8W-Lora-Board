#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v327_netname.py — v3.28.2-review: NETNAME_SINGLETON / NETNAME_SIMILAR / NETNAME_LONG warnings + elecaudit ground aliases."""
import copy
import json
import os
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
sys.path.insert(0, CANON)
from lib import plancheck, elecaudit, textmodel  # noqa: E402

RESULTS = []
FIX = os.path.join(TESTS, 'fixtures', 'frame', 'boost-plan-rc16-corrected.json')
PLAN = json.load(open(FIX, encoding='utf-8'))


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''), flush=True)


def main():
    p = copy.deepcopy(PLAN)
    tn = dict(p['targetNetlist'])
    # Q1.6 -> PGND (only one pin), Q1.4/Q1.5 -> GND (multiple), plus a long net name
    tn['Q1.6'] = 'PGND'; tn['Q1.4'] = 'GND'; tn['Q1.5'] = 'GND'
    tn['Q1.1'] = 'LONG_CUSTOM_NAME_X'
    p['targetNetlist'] = tn
    nn = plancheck.netname_issues(p)
    codes = [x['code'] for x in nn]
    check('N1. a net used by exactly ONE pin (PGND on Q1.6) -> NETNAME_SINGLETON warning',
          any(x['code'] == 'NETNAME_SINGLETON' and x.get('net') == 'PGND' for x in nn), str([(x['code'], x.get('net')) for x in nn])[:160])
    check('N2. several ground-like names (GND + PGND) -> NETNAME_SIMILAR warning with merge-to-GND hint',
          any(x['code'] == 'NETNAME_SIMILAR' and 'GND' in (x.get('nets') or []) and 'PGND' in (x.get('nets') or []) for x in nn), str([x for x in nn if x['code'] == 'NETNAME_SIMILAR'])[:180])
    check('N3. a long net name -> NETNAME_LONG warning (wider label text = collision risk)',
          any(x['code'] == 'NETNAME_LONG' and x.get('net') == 'LONG_CUSTOM_NAME_X' for x in nn))
    # fix PGND -> GND: singleton + similar disappear
    p2 = copy.deepcopy(p); p2['targetNetlist']['Q1.6'] = 'GND'; p2['targetNetlist']['Q1.1'] = 'GND'
    nn2 = plancheck.netname_issues(p2)
    check('N4. after merging PGND->GND and renaming the long net: no NETNAME_SINGLETON / NETNAME_SIMILAR warnings left',
          not any(x['code'] in ('NETNAME_SINGLETON', 'NETNAME_SIMILAR') for x in nn2), str([(x['code'], x.get('net')) for x in nn2])[:160])
    # non-blocking: validate stats carry the count; boost fixture has 0
    iss, st = plancheck.validate_plan(PLAN)
    check('N5. validate still 0 issues for the clean boost fixture; stats.netnameWarnings == 0', iss == [] and st.get('netnameWarnings') == 0, str(st.get('netnameWarnings')))
    check('N6. netname warnings are reported in stats (non-blocking) — not as validate issues',
          all(x['code'] not in ('NETNAME_SINGLETON', 'NETNAME_SIMILAR', 'NETNAME_LONG') for x in iss))

    # elecaudit: more ground pin aliases (VEE / SGND)
    mini = {'parts': [{'ref': 'U9', 'value': 'X'}], 'targetNetlist': {'U9.1': 'VOUT', 'U9.2': 'GND', 'U9.3': 'VOUT'}, 'pinNames': {'U9': {'1': 'VEE', '2': 'SGND', '3': 'IN'}}, 'nc': []}
    r = elecaudit.audit(mini)
    check('N7. elecaudit: pin named VEE on a non-ground net -> GROUND_PIN_NOT_GROUND (ground aliases extended)',
          any(e['code'] == 'GROUND_PIN_NOT_GROUND' and e.get('pin') == '1' for e in r['errors']), str([e['code'] + ':' + str(e.get('pin')) for e in r['errors']])[:100])
    mini['targetNetlist']['U9.1'] = 'GND'
    r2 = elecaudit.audit(mini)
    check('N8. VEE / SGND on GND nets -> no GROUND_PIN_NOT_GROUND', r2['ok'], str([e['code'] for e in r2['errors']])[:80])
    src = open(os.path.join(CANON, 'lib', 'textmodel.py'), encoding='utf-8').read()
    check('N9. text-collision fix hint mentions shortening the net name', 'shorten the net name' in src)
    src2 = open(os.path.join(CANON, 'plan_tool.py'), encoding='utf-8').read()
    check('N10. plan_tool validate prints NETNAME WARNINGS and WIRE COLLISION WARNINGS (non-blocking)',
          'NETNAME WARNINGS' in src2 and 'WIRE COLLISION WARNINGS' in src2)
    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v327_netname (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    try:
        json.dump({'suite': 'test_v327_netname.py', 'version': 'v3.28.2-review', 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(ROOT, 'logs', 'test_v327_netname-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
