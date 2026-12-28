#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v322b_collision_lenient.py — rc27.3 (Codex P0 hard gate): text-collision lint findings now
FAIL lint_zero (the old v3.22 warning-only leniency is gone); other lint rules and DRC still fail."""
import copy
import json
import os
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
sys.path.insert(0, CANON)
from lib import gate  # noqa: E402

RESULTS = []
F = os.path.join(TESTS, 'fixtures', 'readback', 'f407')
P = json.load(open(os.path.join(CANON, 'plans', 'f407.json'), encoding='utf-8'))
RB = json.load(open(os.path.join(F, 'final_readback.json'), encoding='utf-8'))
SHOTS = {'final': os.path.join(F, 'shots', '05_final_export.png'), 'all': [os.path.join(F, 'shots', '05_final_export.png')]}


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''), flush=True)


def fails(g):
    return [c['name'] for c in g['checks'] if not c['ok']]


def main():
    rb = copy.deepcopy(RB)
    rb['lint'] = {'total': 2, 'counts': {'LBL-LBL': 1, 'LBL-ATTR': 1},
                  'findings': [{'rule': 'LBL-LBL', 'message': 'net label overlap'}, {'rule': 'LBL-ATTR', 'message': 'label vs attr'}]}
    g = gate.evaluate(P, rb, True, SHOTS)
    check('T1. rc27.3 HARD GATE: lint with ONLY text-collision rules (LBL-LBL/LBL-ATTR) FAILS lint_zero (old leniency removed)', 'lint_zero' in fails(g), str(fails(g)))
    check('T2. the text collisions are still LISTED in textCollisionWarnings (2) for diagnosis', len(g.get('textCollisionWarnings') or []) == 2, str(g.get('textCollisionWarnings'))[:160])
    rb2 = copy.deepcopy(RB)
    rb2['lint'] = {'total': 1, 'counts': {'NET-OPEN': 1}, 'findings': [{'rule': 'NET-OPEN', 'message': 'open net'}]}
    g2 = gate.evaluate(P, rb2, True, SHOTS)
    check('T3. a NON-text lint rule still fails lint_zero', 'lint_zero' in fails(g2), str(fails(g2)))
    rb3 = copy.deepcopy(rb)
    rb3['drc'] = {'total': 1, 'rules': {'CHECKFLOATPIN': 1}, 'items': [{'rule': 'CHECKFLOATPIN', 'prims': ['U1.1']}]}
    g3 = gate.evaluate(P, rb3, True, SHOTS)
    check('T4. DRC is NOT relaxed by the text leniency: a fatal DRC finding still fails', any(n in fails(g3) for n in ('drc_zero', 'drc_classified', 'electrical_review_pass')), str(fails(g3)))
    fails_ = [r for r in RESULTS if not r[1]]
    print('\n==== test_v322b_collision_lenient (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails_), len(fails_)))
    sys.exit(0 if not fails_ else 1)


if __name__ == '__main__':
    main()
