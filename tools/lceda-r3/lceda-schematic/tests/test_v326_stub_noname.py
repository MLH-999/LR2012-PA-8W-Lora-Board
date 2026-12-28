#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v326_stub_noname.py — v3.28.2-review (Option A rollback fix for ONENETNAME x7):
  stub wires are NET-LESS; gate.labels_match_plan accepts the stub anchor as a valid anchor."""
import copy
import json
import os
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
sys.path.insert(0, CANON)
from lib import gate, jsgen, anchor_model  # noqa: E402

RESULTS = []
F = os.path.join(TESTS, 'fixtures', 'readback', 'f407')
P = json.load(open(os.path.join(CANON, 'plans', 'f407.json'), encoding='utf-8'))
RB = json.load(open(os.path.join(F, 'final_readback.json'), encoding='utf-8'))
_FINAL = os.path.join(F, 'shots', '05_final_export.png')
SHOTS = {'final': _FINAL, 'final_size': os.path.getsize(_FINAL) if os.path.exists(_FINAL) else 0, 'final_nonblank': True, 'all': [_FINAL]}


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''), flush=True)


def byname(g):
    return {c['name']: c for c in g['checks']}


def main():
    # pick a plan label that exists in the readback, remove it from readback -> labels_match_plan fails
    rb = copy.deepcopy(RB)
    lab = P['labels'][0]
    cands = anchor_model.candidate_anchors(P, lab)
    lead, ex, ey = cands[0]
    rb['labels'] = [l for l in rb['labels'] if not (l['net'] == lab['net'] and abs(l['x'] - ex) < 0.8 and abs(l['y'] - ey) < 0.8)]
    g0 = gate.evaluate(P, rb, True, dict(SHOTS, fast_no_block_shots=True))
    check('N1. remove one readback label -> labels_match_plan FAIL (baseline)', byname(g0)['labels_match_plan']['ok'] is False, byname(g0)['labels_match_plan']['detail'][:120])
    rep = [{'net': lab['net'], 'ref': lab['ref'], 'pin': str(lab['pin']), 'x': ex, 'y': ey}]
    g1 = gate.evaluate(P, rb, True, dict(SHOTS, fast_no_block_shots=True, label_repairs=rep))
    d = byname(g1)['labels_match_plan']
    check('N2. with a stub-anchor repair record, labels_match_plan accepts the stub anchor (stubMatched=1)', d['ok'] is True and 'stubMatched=1' in d['detail'], d['detail'][:160])
    check('N3. a repair record for a DIFFERENT label/net does not make it pass', byname(gate.evaluate(P, rb, True, dict(SHOTS, fast_no_block_shots=True, label_repairs=[{'net': 'X', 'ref': 'Z9', 'pin': '1', 'x': ex, 'y': ey}])))['labels_match_plan']['ok'] is False)

    js = jsgen.stage_label_stub(P, [{'net': None, 'x1': 0, 'y1': 0, 'x2': 30, 'y2': 0, 'ref': 'R1.1'}])
    check('N4. stage_label_stub with net=None creates a PLAIN wire (no net name): `s.net ? create(..., net) : create(...)` (no 2nd net name => no ONENETNAME)',
          's.net ?' in js and 'eda.sch_PrimitiveWire.create([s.x1,s.y1,s.x2,s.y2])' in js)
    src = open(os.path.join(CANON, 'run_eda.py'), encoding='utf-8').read()
    check('N5. run_eda _label_stub_repair uses net=None and records stub anchors; final gate passes label_repairs to gate.evaluate',
          "'net': None" in src and "'label_repairs':" in src and "self.ck['labelRepairs']" in src)
    check('N6. version is 3.28.2-review', 'EXECUTOR_VERSION = "3.28.2-review"' in src)
    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v326_stub_noname (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    try:
        json.dump({'suite': 'test_v326_stub_noname.py', 'version': 'v3.28.2-review', 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(ROOT, 'logs', 'test_v326_stub_noname-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
