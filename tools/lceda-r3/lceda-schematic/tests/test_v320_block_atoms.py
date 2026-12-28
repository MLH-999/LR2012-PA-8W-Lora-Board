#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v320_block_atoms.py — v3.28.2-review: FAST mode (blockAtoms) = ONE atom per function block.

Measured on the FakeEda f407 mock: legacy 132 invokes -> FAST 64 invokes, same gate PASS, same 12 full DRC.
(Boost rc9 real run: 19 atoms = 2 label batches + 16 device2 atoms → FAST = 6 atoms.)
"""
import copy
import io
import contextlib
import json
import os
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
sys.path.insert(0, CANON)
sys.path.insert(0, TESTS)
import run_eda  # noqa: E402
from fake_eda import FakeEda  # noqa: E402

RESULTS = []
FIX = os.path.join(TESTS, 'fixtures', 'frame')
PLAN = json.load(open(os.path.join(FIX, 'boost-plan-rc16-corrected.json'), encoding='utf-8'))
F407 = json.load(open(os.path.join(CANON, 'plans', 'f407.json'), encoding='utf-8'))
CFG = json.load(open(os.path.join(CANON, 'config.json'), encoding='utf-8'))
# LEGACY_CHECKMODE: these tests assert the per-atom/block-DRC behaviour -> pin the legacy check mode
CFG['batchLimits']['checkMode'] = 'atom'
CFG['batchLimits']['blockAtoms'] = False  # LEGACY_BLOCKATOMS: legacy per-device atom assertions


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:400]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:240] if detail else ''), flush=True)


def run_mock(plan, board, block_atoms, tag):
    cfg = copy.deepcopy(CFG)
    cfg.setdefault('batchLimits', {})['blockAtoms'] = block_atoms
    out = os.path.join(TESTS, '_tmp_v320_%s' % tag)
    os.makedirs(out, exist_ok=True)
    fake = FakeEda(plan)
    br = run_eda.BoardRun(fake, board, cfg, out, plan=copy.deepcopy(plan), fresh=True, allow_clear=True)
    with contextlib.redirect_stdout(io.StringIO()):
        g = br.run()
    try:
        perf = json.load(open(os.path.join(out, board, 'perf.json'), encoding='utf-8'))
        br.counters.update(perf.get('counters') or {})
    except Exception:
        pass
    return g, br


def main():
    lim0 = dict(run_eda.DEFAULT_LIMITS); lim0['blockAtoms'] = False; lim0['checkMode'] = 'atom'
    lim1 = dict(run_eda.DEFAULT_LIMITS); lim1['blockAtoms'] = True; lim1['checkMode'] = 'atom'
    s0 = run_eda.build_stages(PLAN, lim0); s1 = run_eda.build_stages(PLAN, lim1)
    a0 = [x for x in s0 if x['kind'] == 'atom']; a1 = [x for x in s1 if x['kind'] == 'atom']
    k1 = [x['payload'].get('kind') for x in a1]
    check('B1. legacy mode: many atoms (one per 2-pin device / label batch)', len(a0) > len(a1) and len(a0) >= 10, 'legacy atoms=%d' % len(a0))
    check('B2. FAST mode: exactly ONE atom per route block (6 blocks -> 6 atoms; 5 merged block-batch + 1 single-atom block)',
          len(a1) == 6 and k1.count('block-batch') == 5, 'fast atoms=%d kinds=%s' % (len(a1), k1))
    it0 = sum(sum(len(s['items']) for s in x['payload']['sides']) for x in a0)
    it1 = sum(sum(len(s['items']) for s in x['payload']['sides']) for x in a1)
    check('B3. FAST atoms carry all %d items of their block; block DRC (6) and final read (1) unchanged' % it1,
          it0 == it1 and len([x for x in s1 if x['kind'] == 'block_drc']) == 6 == len([x for x in s0 if x['kind'] == 'block_drc'])
          and len([x for x in s1 if x['kind'] == 'final']) == 1, '%d vs %d' % (it0, it1))

    g0, br0 = run_mock(F407, 'f407', False, 'f407_legacy')
    g1, br1 = run_mock(F407, 'f407', True, 'f407_fast')
    check('B4. legacy f407 mock run: PASS, 37 atoms, 12 full DRC, 132 invokes',
          g0.get('status') == 'PASS' and br0.counters.get('atomicTaskCount') == 37 and br0.counters.get('fullDrcCalls') == 12 and br0.counters.get('invokes') == 132,
          'status=%s atoms=%s drc=%s inv=%s' % (g0.get('status'), br0.counters.get('atomicTaskCount'), br0.counters.get('fullDrcCalls'), br0.counters.get('invokes')))
    check('B5. FAST f407 mock run: gate PASS, 11 atoms (one per route block), same 12 full DRC (no checks skipped)',
          g1.get('status') == 'PASS' and br1.counters.get('atomicTaskCount') == 11 and br1.counters.get('fullDrcCalls') == 12,
          'status=%s atoms=%s drc=%s' % (g1.get('status'), br1.counters.get('atomicTaskCount'), br1.counters.get('fullDrcCalls')))
    check('B6. FAST f407 run uses far fewer EDA invokes (132 -> 64 = -51%)', br1.counters.get('invokes') < br0.counters.get('invokes'),
          'legacy=%s fast=%s' % (br0.counters.get('invokes'), br1.counters.get('invokes')))
    ok0 = {c['name']: c['ok'] for c in g0['checks']}; ok1 = {c['name']: c['ok'] for c in g1['checks']}
    check('B7. FAST gate has the same check names and all PASS (netlist_diff_zero / drc_zero / lint_zero / labels_match_plan ...)',
          set(ok0) == set(ok1) and all(ok1.values()), 'checks=%d' % len(ok1))
    check('B8. v3.22: blockAtoms default is now True (fast default); legacy tests pin blockAtoms False; --block-atoms CLI still exists',
          run_eda.DEFAULT_LIMITS.get('blockAtoms') is True and '--block-atoms' in open(os.path.join(CANON, 'run_eda.py'), encoding='utf-8').read())

    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v320_block_atoms (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    try:
        json.dump({'suite': 'test_v320_block_atoms.py', 'version': 'v3.28.2-review', 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'f407_legacy': {'invokes': br0.counters.get('invokes'), 'atoms': br0.counters.get('atomicTaskCount'), 'drc': br0.counters.get('fullDrcCalls')},
                   'f407_fast': {'invokes': br1.counters.get('invokes'), 'atoms': br1.counters.get('atomicTaskCount'), 'drc': br1.counters.get('fullDrcCalls')},
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(ROOT, 'logs', 'test_v320_block_atoms-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
