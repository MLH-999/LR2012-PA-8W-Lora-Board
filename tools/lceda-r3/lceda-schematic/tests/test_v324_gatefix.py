#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v324_gatefix.py — v3.28.2-review: rc23 real-EDA feedback fixes.
  #2 DRC style-warning downgrade depends ONLY on electrical checks (not on label/screenshot failures)
  #3 batch_screenshots_exist non-blocking in fast mode (checkMode=final)
  #1 missing-label detection at final readback (+ wire stub repair stage exists)
"""
import copy
import json
import os
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
sys.path.insert(0, CANON)
sys.path.insert(0, TESTS)
from lib import gate, jsgen  # noqa: E402
import run_eda  # noqa: E402

RESULTS = []
F = os.path.join(TESTS, 'fixtures', 'readback', 'f407')
P = json.load(open(os.path.join(CANON, 'plans', 'f407.json'), encoding='utf-8'))
RB = json.load(open(os.path.join(F, 'final_readback.json'), encoding='utf-8'))
_FINAL = os.path.join(F, 'shots', '05_final_export.png')
SHOTS = {'final': _FINAL, 'final_size': os.path.getsize(_FINAL) if os.path.exists(_FINAL) else 0, 'final_nonblank': True, 'all': [_FINAL]}
# Keep the two original RC9 regression checks executable from the release ZIP itself.
RC9 = os.path.join(TESTS, 'fixtures', 'readback', 'rc9')
RC9_PLAN = os.path.join(RC9, 'plan.json')
RC9_RB = os.path.join(RC9, 'final_readback.json')


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''), flush=True)


def byname(g):
    return {c['name']: c for c in g['checks']}


def main():
    # ---------- #2: DRC downgrade independent of non-electrical failures
    rb = copy.deepcopy(RB)
    rb['drc'] = {'total': 2, 'rules': {'SHOWDANDLING': 1, 'ATTRMATCHCODE': 1},
                 'items': [{'rule': 'SHOWDANDLING', 'prims': ['U1']}, {'rule': 'ATTRMATCHCODE', 'prims': ['R1']}]}
    g = gate.evaluate(P, rb, True, dict(SHOTS, all=[]))   # all=[] -> batch_screenshots_exist fails (non-electrical)
    bn = byname(g)
    check('G1. style-only DRC warnings (SHOWDANDLING/ATTRMATCHCODE) downgrade drc_zero even when a NON-electrical check fails (batch_screenshots)',
          bn['drc_zero']['ok'] is True and bn['drc_zero'].get('downgraded') is True and bn['batch_screenshots_exist']['ok'] is False,
          'drc_zero=%s downgraded=%s shots=%s' % (bn['drc_zero']['ok'], bn['drc_zero'].get('downgraded'), bn['batch_screenshots_exist']['ok']))
    check('G2. gate still overall FAIL because the non-electrical screenshot check failed (downgrade only affects DRC)',
          g['status'] == 'FAIL' and g['drawing_gate_pass'] is False, g['status'])
    g_ok = gate.evaluate(P, rb, True, dict(SHOTS, fast_no_block_shots=True))
    check('G3. with all other checks OK + style-only DRC -> PASS_WITH_WARNINGS (drc_zero shown as downgraded, warnings listed)',
          g_ok['status'] == 'PASS_WITH_WARNINGS' and byname(g_ok)['drc_zero'].get('downgraded') is True and len(g_ok.get('warnings', [])) == 2, g_ok['status'])
    rb_elec = copy.deepcopy(rb); rb_elec['netlist'] = copy.deepcopy(rb['netlist']);
    # break netlist -> electrical check fails -> downgrade must NOT happen
    k0 = next(iter(rb_elec['netlist'])); pn0 = next(iter(rb_elec['netlist'][k0])); rb_elec['netlist'][k0][pn0] = 'WRONGNET'
    g_el = gate.evaluate(P, rb_elec, True, SHOTS)
    check('G4. if an ELECTRICAL check fails (netlist_diff_zero), style DRC is NOT downgraded (drc_zero stays FAIL)',
          byname(g_el)['drc_zero']['ok'] is False and 'netlist_diff_zero' in [c['name'] for c in g_el['checks'] if not c['ok']], g_el['status'])

    # ---------- #3: fast mode screenshots
    g_fast = gate.evaluate(P, rbbase := copy.deepcopy(RB), True, {'final': SHOTS['final'], 'all': [], 'fast_no_block_shots': True})
    check('G5. checkMode=final (fast): batch_screenshots_exist is non-blocking (got 0 block shots -> ok=True, marked fast mode)',
          byname(g_fast)['batch_screenshots_exist']['ok'] is True and 'fast mode' in byname(g_fast)['batch_screenshots_exist']['detail'], byname(g_fast)['batch_screenshots_exist']['detail'][:80])

    # ---------- #1: missing label detection at final readback
    if os.path.exists(RC9_RB) and os.path.exists(RC9_PLAN):
        plan9 = json.load(open(RC9_PLAN, encoding='utf-8'))
        rb9 = json.load(open(RC9_RB, encoding='utf-8'))
        dummy = type('D', (), {})(); dummy.plan = plan9
        miss0 = run_eda.BoardRun._missing_labels(dummy, rb9)
        check('L1. rc9 readback: all 47 plan labels found -> _missing_labels == []', miss0 == [], str(len(miss0)))
        rb9b = copy.deepcopy(rb9)
        target = next(l for l in rb9b['labels'] if l['net'] == 'GND')
        rb9b['labels'] = [l for l in rb9b['labels'] if l is not target]
        miss1 = run_eda.BoardRun._missing_labels(dummy, rb9b)
        check('L2. remove one readback label -> _missing_labels detects exactly that plan label (net+ref.pin)', len(miss1) == 1 and miss1[0]['net'] == 'GND', str(miss1)[:120])
    else:
        print('  (rc9 artifacts not found - skipping L1/L2)')
    js = jsgen.stage_label_stub(P, [{'net': 'GND', 'x1': 65, 'y1': 325, 'x2': 65, 'y2': 355, 'ref': 'J1.A1B12'}])
    check('L3. stage_label_stub JS: creates a named wire stub (eda.sch_PrimitiveWire.create(..., net)) and saves',
          'eda.sch_PrimitiveWire.create([s.x1,s.y1,s.x2,s.y2], s.net)' in js and 'var STUBS=' in js)
    src = open(os.path.join(CANON, 'run_eda.py'), encoding='utf-8').read()
    check('L4. run_eda: final gate auto-calls _missing_labels -> _label_stub_repair -> re-read/re-gate ONCE (flag _label_repair_done)',
          '_label_repair_done' in src and 'return self._final_read_and_gate()' in src and '05_label_repair' in src)
    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v324_gatefix (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    try:
        json.dump({'suite': 'test_v324_gatefix.py', 'version': 'v3.28.2-review', 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(ROOT, 'logs', 'test_v324_gatefix-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
