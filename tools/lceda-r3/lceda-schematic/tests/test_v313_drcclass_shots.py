#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v313_drcclass_shots.py — v3.13/3.14: DRC_COUNT_MISMATCH classification + shots wiring."""
import json
import os
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
sys.path.insert(0, CANON)
from lib import drcclass  # noqa: E402

RESULTS = []


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''), flush=True)


STYLE = [{'rule': 'ATTRMATCHCODE', 'prims': ['R1']}, {'rule': 'SHOWDANDLING', 'prims': ['U1']}]


def main():
    c = drcclass.classify_final({}, {'total': 2, 'items': STYLE}, True)
    check('K1. ATTRMATCHCODE/SHOWDANDLING + netlist verified -> WARNING (not fatal/unknown)', len(c['warning']) == 2 and not c['fatal'] and not c['unknown'])
    c = drcclass.classify_final({}, {'total': 4, 'items': STYLE}, True)
    check('K2. DRC total=4 but 3 parsed items + netlist verified -> DRC_COUNT_MISMATCH is a WARNING (parsing discrepancy, not electrical)',
          any(w['rule'] == 'DRC_COUNT_MISMATCH' for w in c['warning']) and not c['unknown'] and not c['fatal'])
    c = drcclass.classify_final({}, {'total': 4, 'items': STYLE}, False)
    check('K3. count mismatch WITHOUT netlist verification -> unknown/fatal (cannot dismiss)', len(c['unknown']) >= 1 or len(c['fatal']) >= 1)
    c = drcclass.classify_final({}, {'total': 1, 'items': [{'rule': 'SOME_NEW_RULE', 'prims': []}]}, True)
    check('K4. unrecognised rule name -> UNKNOWN (default fail, no whitelist)', len(c['unknown']) == 1)
    c = drcclass.classify_final({}, {'total': 1, 'items': [{'rule': 'CHECKFLOATPIN', 'prims': ['U1.1']}]}, True)
    check('K5. CHECKFLOATPIN at final -> FATAL (electrical, not a style warning)', len(c['fatal']) == 1)
    src = open(os.path.join(CANON, 'run_eda.py'), encoding='utf-8').read()
    check('K6. shots wiring: _final_gate allshots = ck shots + actual shots/*.png files (resume/merge-safe)', 'os.listdir(self.shots)' in src and 'allshots' in src)
    gsrc = open(os.path.join(CANON, 'lib', 'gate.py'), encoding='utf-8').read()
    check('K7. gate keeps threshold n>=3 for batch_screenshots_exist (not downgraded to INFO) and has PASS_WITH_WARNINGS status',
          "len(shots.get('all') or []) >= 3" in gsrc and 'PASS_WITH_WARNINGS' in gsrc)
    check('K8. version is 3.28.2-review', 'EXECUTOR_VERSION = "3.28.2-review"' in src)
    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v313_drcclass_shots (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    try:
        json.dump({'suite': 'test_v313_drcclass_shots.py', 'version': 'v3.28.2-review', 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(ROOT, 'logs', 'test_v313_drcclass_shots-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
