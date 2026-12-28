#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v327_block_compact.py — Task E: default functional-block compact layout + wired compaction.

Offline only.  Covers:
  * thresholds maxLayoutEnvelopeRatio=0.75 / maxBlockGap=120 and the layout-quality report shape;
  * the DCDC scattered case (BT1/C1/C2/R3 input, U1/L1/C3/C4 power, R1/R2/C5 FB,
    C6/C7/C8/J1 output, R4/D1 indicator) is compacted; before/after, groups, anchor, near;
  * already-compact plan is NOT moved and its hash is NOT changed;
  * wired plan (scatter_example) is compacted too (rigid block move carries its wires);
  * cross-block wires fail closed; over-threshold after compaction -> MAX_LAYOUT_SPREAD;
  * netlist / refs / rotations / blocks / batches preserved; deterministic result & bounded search.
"""
import copy
import json
import os
import sys
import time

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
sys.path.insert(0, CANON)
from lib import layout_compact, plancheck, compact, render_plan  # noqa: E402
from run_eda import prepare_effective_plan  # noqa: E402

RESULTS = []
FIX = os.path.join(TESTS, 'fixtures', 'layout')
PACKED = json.load(open(os.path.join(FIX, 'dcdc-layout-packed.json'), encoding='utf-8'))
SCATTERED = json.load(open(os.path.join(FIX, 'dcdc-layout-scattered.json'), encoding='utf-8'))
EXAMPLE = json.load(open(os.path.join(CANON, 'examples', 'minimal-atomic', 'plan.json'), encoding='utf-8'))
TPLAN = json.load(open(os.path.join(CANON, 'plans', 'tps.json'), encoding='utf-8'))
# A verified compact reference for the no-op requirement.  The original PACKED fixture is retained
# unchanged as a regression input: it looks shelf-packed but violates its own near:U1 intents.
COMPACT_REFERENCE, _COMPACT_REFERENCE_REP = prepare_effective_plan(copy.deepcopy(SCATTERED), {})


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''), flush=True)


def scatter_example():
    p = copy.deepcopy(EXAMPLE)
    for ref in ('R1',):
        q = [x for x in p['parts'] if x['ref'] == ref][0]
        q['x'] += 300; q['y'] += 250
        for pn in p['pins'][ref]:
            p['pins'][ref][pn] = [p['pins'][ref][pn][0] + 300, p['pins'][ref][pn][1] + 250]
        r = p['bodies'][ref]
        p['bodies'][ref] = [r[0] + 300, r[1] + 250, r[2] + 300, r[3] + 250]
    p['meta']['planHash'] = plancheck.plan_hash(p)
    return p


def main():
    th = layout_compact.thresholds({})
    check('E1. default thresholds: maxLayoutEnvelopeRatio=0.75, maxBlockGap=120, maxNearGap=120 (not silently relaxed)',
          th['maxLayoutEnvelopeRatio'] == 0.75 and th['maxBlockGap'] == 120.0 and th['maxNearGap'] == 120.0)
    qb = layout_compact.evaluate(SCATTERED)
    check('E2. layout-quality has blocks(refs/anchor/envelope/nearestBlockGap), envelopeRatio, maxBlockGap, checks, before/after',
          all(k in qb for k in ('blocks', 'envelopeRatio', 'maxBlockGap', 'checks'))
          and all(all(k in b for k in ('id', 'refs', 'anchor', 'envelope', 'nearestBlockGap')) for b in qb['blocks'])
          and 'bodyOverlap' in qb['checks'] and 'labelOverlap' in qb['checks'] and 'outOfBounds' in qb['checks']
          and 'titleBlockKeepout' in qb['checks']
          and 'envelopeRatioOk' in qb['checks'] and 'maxBlockGapOk' in qb['checks']
          and 'nearIntentOk' in qb['checks'] and 'nearIntents' in qb and 'nearIntentViolations' in qb,
          str(list(qb.keys()))[:160])
    packed_repaired, packed_rep = prepare_effective_plan(copy.deepcopy(PACKED), {})
    check('E3. legacy shelf-packed DCDC is NOT falsely called compact: near:U1 violations are detected and repaired',
          plancheck.validate_plan(PACKED)[0] == [] and not layout_compact.evaluate(PACKED)['ok']
          and 'NEAR_INTENT_VIOLATION' in layout_compact.evaluate(PACKED)['failCodes']
          and packed_repaired is not None and layout_compact.evaluate(packed_repaired)['ok'],
          str((packed_rep or {}).get('blockedReason')))
    eff_same, rep_same = prepare_effective_plan(COMPACT_REFERENCE, {})
    check('E4. verified compact plan (ALL thresholds incl. near OK) -> same object, changed=False, hash unchanged',
          eff_same is COMPACT_REFERENCE and rep_same is not None and rep_same.get('changed') is False
          and eff_same['meta']['planHash'] == COMPACT_REFERENCE['meta']['planHash']
          and not rep_same.get('blockShifts'), str(rep_same.get('status')))
    check('E5. DCDC scattered fixture is valid (0 issues) before compaction and fails the quality gate on MAX_BLOCK_GAP',
          plancheck.validate_plan(SCATTERED)[0] == [] and (not qb['ok']) and 'MAX_LAYOUT_SPREAD' in qb['failCodes']
          and qb['maxBlockGap'] > 120.0, 'gap=%.1f ratio=%.4f' % (qb['maxBlockGap'], qb['envelopeRatio']))
    check('E6. DCDC fixture follows the task-book groups: INPUT BT1/C1/C2/R3; POWER U1/L1/C3/C4; FEEDBACK R1/R2/C5; OUTPUT C6/C7/C8/J1(+D3); INDICATOR R4/D1',
          all(set(next(b['refs'] for b in PACKED['blocks'] if b['id'] == bid)) == set(refs) for bid, refs in {
              'INPUT': ['BT1', 'C1', 'C2', 'R3'], 'POWER': ['U1', 'L1', 'C3', 'C4'],
              'FEEDBACK': ['R1', 'R2', 'C5'], 'OUTPUT': ['C6', 'C7', 'C8', 'J1', 'D3'],
              'INDICATOR': ['R4', 'D1']}.items()))
    t0 = time.perf_counter()
    eff, rep = prepare_effective_plan(copy.deepcopy(SCATTERED), {})
    dt = time.perf_counter() - t0
    check('E7. scattered DCDC is auto-compacted by default: effective plan returned, status PLACED, new hash, timing < 1s (offline)',
          eff is not None and rep.get('status') == 'PLACED' and eff['meta']['planHash'] != SCATTERED['meta']['planHash']
          and eff['meta']['autoplace']['status'] == 'PLACED' and eff['meta']['autoplace'].get('mode') == 'block-compact'
          and dt < 1.0, 'dt=%.3fs status=%s reason=%s' % (dt, rep.get('status'), rep.get('blockedReason')))
    if eff is None:
        print('\n==== test_v327_block_compact: 6 PASS, %d FAIL (abort) ====' % (len(RESULTS) - 6))
        sys.exit(1)
    qa = layout_compact.evaluate(eff)
    check('E8. after compaction: quality ok, envelopeRatio<=0.75, maxBlockGap<=120, validate 0 issues, hash recomputed',
          qa['ok'] and qa['envelopeRatio'] <= 0.75 and qa['maxBlockGap'] <= 120.0 and plancheck.validate_plan(eff)[0] == []
          and eff['meta']['planHash'] == plancheck.plan_hash(eff),
          'ratio=%.4f->%.4f gap=%.1f->%.1f' % (qb['envelopeRatio'], qa['envelopeRatio'], qb['maxBlockGap'], qa['maxBlockGap']))
    check('E9. anchor is the main-IC block POWER (anchorRef U1); block order is functional (input->main->feedback->output->indicator)',
          rep.get('anchorBlock') == 'POWER' and rep.get('anchorRef') == 'U1'
          and rep.get('blockOrder', [None])[0] == 'POWER'
          and 'INPUT' in rep.get('blockOrder', []) and 'INDICATOR' in rep.get('blockOrder', []),
          str(rep.get('blockOrder')))
    # Wire-less internal part translations + subsequent rigid block translation are explicit and
    # additive.  Body sizes and rotations must remain unchanged; no hidden scaling or rewiring.
    ok_shifts = True
    old = {p['ref']: p for p in SCATTERED['parts']}; new = {p['ref']: p for p in eff['parts']}
    internal = (rep.get('internalCompaction') or {}).get('partShifts') or {}
    for bid, sh in rep.get('blockShifts', {}).items():
        refs = next(b['refs'] for b in SCATTERED['blocks'] if b['id'] == bid)
        for ref in refs:
            ish = internal.get(ref) or {}
            dx = sh['dx'] + float(ish.get('dx', 0.0)); dy = sh['dy'] + float(ish.get('dy', 0.0))
            if abs((new[ref]['x'] - old[ref]['x']) - dx) > 1e-4 or abs((new[ref]['y'] - old[ref]['y']) - dy) > 1e-4:
                ok_shifts = False
            if any(abs((eff['bodies'][ref][i] - SCATTERED['bodies'][ref][i]) - (dx if i % 2 == 0 else dy)) > 1e-4 for i in range(4)):
                ok_shifts = False
    check('E10. internal + block shifts are recorded/additive; body sizes and rotations unchanged',
          ok_shifts and all(new[r]['rot'] == old[r]['rot'] for r in old)
          and all(len(eff['bodies'][r]) == 4 and abs((eff['bodies'][r][2] - eff['bodies'][r][0]) - (SCATTERED['bodies'][r][2] - SCATTERED['bodies'][r][0])) < 1e-6 for r in old))
    check('E11. netlist & electrical intent unchanged: targetNetlist/pins count/pinRot/nc/blocks/batches identical; netlistUnchanged True',
          eff['targetNetlist'] == SCATTERED['targetNetlist'] and eff['pinRot'] == SCATTERED['pinRot']
          and eff['nc'] == SCATTERED['nc'] and eff['blocks'] == SCATTERED['blocks']
          and eff['batches'] == SCATTERED['batches'] and sorted(eff['pins']) == sorted(SCATTERED['pins'])
          and sum(len(v) for v in eff['pins'].values()) == sum(len(v) for v in SCATTERED['pins'].values())
          and rep.get('netlistUnchanged') is True and eff.get('blocked') == SCATTERED.get('blocked'))
    # near intent: the feedback block should be next to the main power block / U1
    near_fb = qa['nearestBlockGap'].get('FEEDBACK', {})
    check('E12. near is a HARD per-part gate: every near target <=120 and FEEDBACK is adjacent to POWER/U1',
          near_fb.get('block') == 'POWER' and near_fb.get('gap', 999) <= 120.0
          and not qa.get('nearIntentViolations') and qa.get('checks', {}).get('nearIntentOk') is True
          and all(n.get('ok') and n.get('gap') <= 120.0 for n in qa.get('nearIntents') or []),
          str({'feedback': near_fb, 'nearViolations': qa.get('nearIntentViolations')}))
    # determinism: run again on the original scattered plan -> identical result / shifts
    eff2, rep2 = prepare_effective_plan(copy.deepcopy(SCATTERED), {})
    check('E13. deterministic & bounded: a second run yields the same planHash and same blockShifts (no LLM/EDA, no random)',
          eff2 is not None and eff2['meta']['planHash'] == eff['meta']['planHash']
          and rep2.get('blockShifts') == rep.get('blockShifts'))
    # already-compact-but-wired example -> must compact (old behavior skipped wires)
    sc = scatter_example()
    qsc = layout_compact.evaluate(sc)
    effw, repw = prepare_effective_plan(copy.deepcopy(sc), {})
    check('E14. wired plan is NOT skipped anymore: scatter_example (2 wires) fails gap gate -> compacted, wires moved rigidly, validate clean',
          plancheck.validate_plan(sc)[0] == [] and not qsc['ok'] and effw is not None and repw.get('status') == 'PLACED'
          and plancheck.validate_plan(effw)[0] == [] and repw.get('wireTotalLengthBefore') == repw.get('wireTotalLengthAfter')
          and repw.get('netlistUnchanged') is True,
          'reasons=%s' % (qsc.get('failCodes') if not qsc['ok'] else []))
    # anchor SIG -> the wired POWER block is the one that moves; its wires must move rigidly with it
    effw2, repw2 = layout_compact.prepare(copy.deepcopy(sc), {'layoutAnchorBlock': 'SIG'})
    wires_changed = effw2 is not None and any(a.get('pts') != b.get('pts') for a, b in zip(effw2.get('wires', []), sc.get('wires', [])))
    check('E15. wired compaction: with anchor SIG the wired POWER block moves; wire pts changed rigidly, wire length unchanged, validate clean',
          effw2 is not None and wires_changed and repw2.get('wireTotalLengthBefore') == repw2.get('wireTotalLengthAfter')
          and plancheck.validate_plan(effw2)[0] == [] and repw2.get('netlistUnchanged') is True)
    # cross-block wire -> fail closed with CROSS_BLOCK_WIRE (old compact semantics preserved)
    xnp, xrep = layout_compact.compact_plan(TPLAN, {})
    xcodes = [p.get('code') for p in xrep.get('attributionProblems', [])]
    check('E16. cross-block wires cannot be moved safely -> compact_plan fails closed CROSS_BLOCK_WIRE (no silent broken wiring)',
          xnp is None and xrep.get('errorCode') == 'CROSS_BLOCK_WIRE' and 'CROSS_BLOCK_WIRE' in xcodes,
          str(xrep.get('errorCode')))
    # threshold remains enforced after compaction -> MAX_LAYOUT_SPREAD
    bad, brep = layout_compact.prepare(copy.deepcopy(SCATTERED), {'maxBlockGap': 1.0})
    check('E17. thresholds are enforced after compaction: impossible maxBlockGap=1 -> MAX_LAYOUT_SPREAD (no force pass, no silent relaxation)',
          bad is None and brep.get('errorCode') == 'MAX_LAYOUT_SPREAD',
          str(brep.get('errorCode')))
    # quality report fields needed by the task book
    check('E18. layout-quality records envelopes, gaps, before/after, cross-block wires, near results and internal shifts',
          all(k in rep for k in ('blocks', 'blockShifts', 'before', 'after', 'envelopeRatio', 'maxBlockGap',
                                 'crossBlockWires', 'checks', 'nearIntents', 'nearIntentViolations', 'internalCompaction'))
          and rep['before']['maxBlockGap'] > 120 and rep['after']['maxBlockGap'] <= 120
          and all(k in rep['before'] for k in ('envelopeRatio', 'blocks', 'checks')))

    # Review-fix: plan metadata is not a trusted escape hatch from the default layout gate.
    manual = copy.deepcopy(SCATTERED)
    manual.setdefault('meta', {})['layoutMode'] = 'manual'
    manual['meta']['planHash'] = plancheck.plan_hash(manual)
    effm, repm = prepare_effective_plan(manual, {})
    check('E19. meta.layoutMode=manual CANNOT bypass compaction or suppress layout-quality',
          effm is not None and effm is not manual and repm is not None and repm.get('schema') == 'layout-quality/1'
          and layout_compact.evaluate(effm)['ok'],
          str((repm or {}).get('status')))

    bad_near, near_rep = layout_compact.prepare(copy.deepcopy(SCATTERED), {'maxNearGap': 1.0})
    check('E20. impossible per-part near threshold fails closed (no silent relaxation / no forced PASS)',
          bad_near is None and near_rep.get('errorCode') in ('BLOCK_COMPACT_FAILED', 'MAX_LAYOUT_SPREAD'),
          str(near_rep.get('errorCode')))

    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v327_block_compact (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    try:
        os.makedirs(os.path.join(ROOT, 'logs'), exist_ok=True)
        json.dump({'suite': 'test_v327_block_compact.py', 'version': 'v3.28.2-review',
                   'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'before': {'envelopeRatio': qb.get('envelopeRatio'), 'maxBlockGap': qb.get('maxBlockGap')},
                   'after': {'envelopeRatio': qa.get('envelopeRatio'), 'maxBlockGap': qa.get('maxBlockGap')},
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(ROOT, 'logs', 'test_v327_block_compact-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
