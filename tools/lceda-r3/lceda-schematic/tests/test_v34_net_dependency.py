#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v34_net_dependency.py — v3.28.2-review: fix the #1 M3F/HY4F feedback item.

Problem (their report): "R2 原子因一侧带命名线被提前执行，而它的 VOUT_PRE 导轨片段属于后面的 C7–C11，
直接触发失败；定位和恢复用了 12 分 47 秒".  Root cause: atom ordering only used kind/priority +
first appearance; an atom that writes a NAMED wire could run before its same-net unnamed continuation
fragments (which live in other atoms / later blocks).

Fix (`atomic.wire_components` + `run_eda._execute_atom.write_side`): if a side writes a NAMED wire,
complete the WHOLE geometric same-net wire component in that same atomic write ("整条命名网络先建完").
The later atoms that nominally own those wires skip them (coveredBy, idempotent) — no duplicate write,
no reordering of two-pin side1->side2, no check removed.

OFFLINE + FakeEda MOCK ONLY.  Run: python tests/test_v34_net_dependency.py
"""
import copy
import io
import json
import os
import shutil
import sys
import tempfile
import traceback

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
if CANON not in sys.path:
    sys.path.insert(0, CANON)
if TESTS not in sys.path:
    sys.path.insert(0, TESTS)

import run_eda                                                    # noqa: E402
from fake_eda import FakeEda                                      # noqa: E402
from lib import atomic, plancheck                                 # noqa: E402

PY = sys.executable
RESULTS = []
CFG = json.load(open(os.path.join(CANON, 'config.json'), encoding='utf-8'))
# LEGACY_CHECKMODE: these tests assert the per-atom/block-DRC behaviour -> pin the legacy check mode
CFG['batchLimits']['checkMode'] = 'atom'
CFG['batchLimits']['blockAtoms'] = False  # LEGACY_BLOCKATOMS: legacy per-device atom assertions
EXAMPLE = json.load(open(os.path.join(CANON, 'plan.example.json'), encoding='utf-8'))
F407 = json.load(open(os.path.join(CANON, 'plans', 'f407.json'), encoding='utf-8'))
TPS = json.load(open(os.path.join(CANON, 'plans', 'tps.json'), encoding='utf-8'))


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''), flush=True)
    return bool(cond)


def run_mock(plan, board, outroot, fresh=True, allow_clear=True, fake=None, limits=None):
    fake = fake or FakeEda(plan)
    br = run_eda.BoardRun(fake, board, CFG, outroot, plan=plan, fresh=fresh, allow_clear=allow_clear)
    if limits:
        br.limits.update(limits)
    buf = io.StringIO()
    import contextlib
    with contextlib.redirect_stdout(buf):
        g = br.run()
    return br, g, fake, buf.getvalue()


def atom_of_wire(plan, wi):
    for a in atomic.build_atomic_tasks(plan):
        for s in a['sides']:
            if any(it['t'] == 'w' and it['i'] == wi for it in s['items']):
                return a


def created_wires(ck):
    """list of (stageId, wireId) for every created w-item recorded in the checkpoint."""
    out = []
    for sid, rec in ck.get('stages', {}).items():
        if not sid.startswith('03_atom_'):
            continue
        for w in (rec.get('writes') or []):
            for c in (w.get('created') or []):
                if c.startswith('w'):
                    out.append((sid, int(c[1:])))
    return out


def skipped_wires(ck):
    out = []
    for sid, rec in ck.get('stages', {}).items():
        if not sid.startswith('03_atom_'):
            continue
        for w in (rec.get('writes') or []):
            for c in (w.get('skipped') or []):
                if c.startswith('w'):
                    out.append((sid, int(c[1:])))
    return out


def main():
    # ------------------------------------------------------------------ components
    cf = atomic.net_component_wires(F407)
    ct = atomic.net_component_wires(TPS)
    ce = atomic.net_component_wires(EXAMPLE)
    check('D1. wire_components(f407): named XI wires [0,1] (w0 named + w1 unnamed continuation) are ONE net component', cf[0] == [0, 1] and cf[1] == [0, 1], str(cf[0]))
    check('D2. wire_components(f407): the 3V3 backbone [36..51] (16 wires, w36 named) is ONE component', cf[36] == list(range(36, 52)) and cf[51] == list(range(36, 52)), str(cf[36])[:80])
    check('D3. wire_components(tps): VIN_12V [0..4], VOUT_5V [19..24], FB [29,30,31] are components', ct[0] == [0, 1, 2, 3, 4] and ct[19] == [19, 20, 21, 22, 23, 24] and ct[29] == [29, 30, 31])
    check('D4. example (no named wires): every wire is its own component', all(ce[i] == [i] for i in range(len(EXAMPLE['wires']))))
    # ------------------------------------------------------------------ regression shape (the reported bug pattern)
    a_hse = atom_of_wire(F407, 0); a_owner1 = atom_of_wire(F407, 1)
    a_dec = atom_of_wire(F407, 36)
    own_hse = [it['i'] for s in a_hse['sides'] for it in s['items'] if it['t'] == 'w']
    own_dec = [it['i'] for s in a_dec['sides'] for it in s['items'] if it['t'] == 'w']
    check('D5. REGRESSION SHAPE: atom HSE_00 has named w0 but NOT its continuation w1 (w1 belongs to another atom) -> old order would check before the net is complete',
          a_hse['stageId'] == '03_atom_HSE_00' and own_hse == [0, 4] and a_owner1['stageId'] != a_hse['stageId'] and 1 not in own_hse
          and any(it['i'] == 1 for s in a_owner1['sides'] for it in s['items'] if it['t'] == 'w'), '%s owns w0, %s owns w1' % (a_hse['stageId'], a_owner1['stageId']))
    check('D6. REGRESSION SHAPE: rail atom DECOUPLING_00 has named w36 (3V3) but NOT the 15 continuation wires w37..w51 (they were in later atoms)',
          a_dec['stageId'] == '03_atom_DECOUPLING_00' and own_dec == [36] and len(set(range(37, 52)) - set(own_dec)) == 15, str(own_dec))
    check('D7. static: netBackbone limit is ON by default and the run_eda write path uses atomic.net_component_wires', run_eda.DEFAULT_LIMITS.get('netBackbone') is True and CFG['batchLimits'].get('netBackbone') is True
          and 'net_component_wires' in open(os.path.join(CANON, 'run_eda.py'), encoding='utf-8').read())

    tmp = tempfile.mkdtemp(prefix='v34_f407_')
    try:
        # ------------------------------------------------------------------ f407 with the fix
        fake = FakeEda(F407)
        br, g, fake, log = run_mock(F407, 'f407', tmp, fake=fake)
        ck = json.load(open(os.path.join(tmp, 'f407', 'checkpoint.json'), encoding='utf-8'))
        check('D8. f407 mock run with the fix: gate PASS, 37 atoms, 12 full DRC (unchanged checks), invokes 132 (was 131: +1 chunk for the 16-wire backbone)',
              g.get('status') == 'PASS' and br.counters['fullDrcCalls'] == 12 and sum(1 for v in br.counters['stageKind'].values() if v == 'atom') == 37
              and br.counters['invokes'] == 132, 'invokes=%s' % br.counters['invokes'])
        check('D9. f407: net-backbone completion fired and added 16 wire-items (1 for HSE_00 + 15 for DECOUPLING_00)',
              br.counters.get('netBackboneExtraWires') == 16 and 'net-backbone completion' in log, str(br.counters.get('netBackboneExtraWires')))
        hse_w = ck['stages']['03_atom_HSE_00']['writes']
        check('D10. REGRESSION (named wire in the middle, unnamed continuation after): HSE_00 now writes w0 AND w1 in the SAME atomic write -> net complete before its local check',
              hse_w[0]['created'] == ['w0', 'w1'], str(hse_w[0]['created']))
        dec_w = ck['stages']['03_atom_DECOUPLING_00']['writes']
        dec_created = [c for w in dec_w for c in (w.get('created') or []) if c.startswith('w')]
        check('D11. REGRESSION: rail atom DECOUPLING_00 writes the whole 3V3 backbone w36..w51 in 2 chunks of <=8 (atomItems), not just w36',
              dec_created == ['w%d' % i for i in range(36, 52)] and [len(w['created']) for w in dec_w] == [8, 8], str(dec_created))
        cw = created_wires(ck)
        ids = [i for _sid, i in cw]
        check('D12. no duplicate wire writes: every plan wire is created exactly once across all atom stages (65 wires)',
              len(ids) == len(F407['wires']) == 65 and len(set(ids)) == 65, '%d created / %d unique' % (len(ids), len(set(ids))))
        sk = skipped_wires(ck)
        own_skip = [i for sid, i in sk if sid == a_owner1['stageId']]
        check('D13. the atom that nominally owned the continuation wire now SKIPS it (idempotent coveredBy; e.g. w1 skipped in its owner atom %s)' % a_owner1['stageId'],
              1 in own_skip, 'owner=%s skipped=%s' % (a_owner1['stageId'], sorted(set(own_skip))[:10]))
        # compare against the pre-fix behaviour via the limit switch (proves the fix is what changes it)
        tmp_old = tempfile.mkdtemp(prefix='v34_old_')
        try:
            fake_o = FakeEda(F407)
            br_o, g_o, fake_o, log_o = run_mock(F407, 'f407', tmp_old, fake=fake_o, limits={'netBackbone': False})
            ck_o = json.load(open(os.path.join(tmp_old, 'f407', 'checkpoint.json'), encoding='utf-8'))
            hse_o = ck_o['stages']['03_atom_HSE_00']['writes']
            dec_o = [c for w in ck_o['stages']['03_atom_DECOUPLING_00']['writes'] for c in (w.get('created') or []) if c.startswith('w')]
            check('D14. with netBackbone OFF (old behaviour): HSE_00 creates only w0, DECOUPLING_00 only w36; the continuation wires are created later by their own atoms -> the "named wire early, continuation later" gap',
                  hse_o[0]['created'] == ['w0'] and dec_o == ['w36'] and br_o.counters.get('netBackboneExtraWires', 0) == 0
                  and 1 in [i for sid, i in created_wires(ck_o) if sid == a_owner1['stageId']], 'old HSE=%s DEC=%s' % (hse_o[0]['created'], dec_o))
        finally:
            shutil.rmtree(tmp_old, ignore_errors=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    tmp = tempfile.mkdtemp(prefix='v34_tps_')
    try:
        fake = FakeEda(TPS)
        br, g, fake, log = run_mock(TPS, 'tps', tmp, fake=fake)
        ck = json.load(open(os.path.join(tmp, 'tps', 'checkpoint.json'), encoding='utf-8'))
        check('D15. tps mock run: gate PASS_WITH_BLOCKED, 22 atoms, 8 full DRC; net-backbone added 13 wire-items; invokes 77 unchanged',
              g.get('status') == 'PASS_WITH_BLOCKED' and br.counters['fullDrcCalls'] == 8 and br.counters['invokes'] == 77
              and br.counters.get('netBackboneExtraWires') == 13, 'extra=%s invokes=%s' % (br.counters.get('netBackboneExtraWires'), br.counters['invokes']))
        vin = [c for w in ck['stages']['03_atom_VIN_INPUT_01']['writes'] for c in (w.get('created') or []) if c.startswith('w')]
        sw = [c for w in ck['stages']['03_atom_SW_VOUT_00']['writes'] for c in (w.get('created') or []) if c.startswith('w')]
        fb = [c for w in ck['stages']['03_atom_FEEDBACK_00']['writes'] for c in (w.get('created') or []) if c.startswith('w')]
        check('D16. tps: named-wire atoms complete their nets: VIN_INPUT_01 writes VIN_12V w0..w4; SW_VOUT_00 writes VOUT_5V w19..w24; FEEDBACK_00 writes FB {29,30,31}',
              vin == ['w0', 'w1', 'w2', 'w3', 'w4'] and sw == ['w%d' % i for i in range(19, 25)] and sorted(int(x[1:]) for x in fb) == [29, 30, 31],
              'vin=%s sw=%s fb=%s' % (vin, sw, fb))
        ids = [i for _s, i in created_wires(ck)]
        check('D17. tps: every wire created exactly once (33 wires)', len(ids) == len(TPS['wires']) == 33 and len(set(ids)) == 33, '%d/%d' % (len(ids), len(set(ids))))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    check('D18. EXECUTOR_VERSION bumped to 3.28.2-review (semantics changed: net-backbone completion)', run_eda.EXECUTOR_VERSION == '3.28.2-review')

    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v34_net_dependency (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    try:
        json.dump({'suite': 'test_v34_net_dependency.py', 'version': 'v3.28.2-review', 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(ROOT, 'logs', 'test_v34_net_dependency-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
