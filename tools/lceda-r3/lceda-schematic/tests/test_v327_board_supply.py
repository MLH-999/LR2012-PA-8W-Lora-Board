#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v327_board_supply.py — v3.28.2-review: Board precheck + supply-role / LED-polarity audit.

Offline / FakeEda ONLY.  Covers the RC27 前置修复 task on the rc28 base:
  A. schematic-only project (no Board/PCB association) fails BEFORE the first write with
     BOARD_REQUIRED; exactly one read-only invoke (00_open); 0 writes; error/result/readback kept.
  B. net-role graph GROUND / SUPPLY / OPEN_DRAIN_SINK / SWITCH_NODE / UNKNOWN; SUPPLY propagates
     only through a two-pin resistor; old 555 D2 reverse -> POLARITY_REVERSED; fixed D2 ->
     POLARITY_OK; unknown roles remain UNVERIFIED and the final product is COMPLETE_WITH_BLOCKED.
"""
import contextlib
import copy
import io
import json
import os
import sys
import tempfile

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
sys.path.insert(0, CANON)
sys.path.insert(0, TESTS)
from lib import elecaudit, gate, plancheck  # noqa: E402
import run_eda  # noqa: E402
from fake_eda import FakeEda  # noqa: E402

RESULTS = []
CFG = json.load(open(os.path.join(CANON, 'config.json'), encoding='utf-8'))
F407 = json.load(open(os.path.join(CANON, 'plans', 'f407.json'), encoding='utf-8'))
EXAMPLE = json.load(open(os.path.join(CANON, 'examples', 'minimal-atomic', 'plan.json'), encoding='utf-8'))
SUP = os.path.join(TESTS, 'fixtures', 'supply')
OLD = json.load(open(os.path.join(SUP, '555-old-with-pinnames.json'), encoding='utf-8'))
FIXED = json.load(open(os.path.join(SUP, '555-rc26-plan.json'), encoding='utf-8'))
NEG = json.load(open(os.path.join(SUP, '555-rc26-d2-reversed-negative.json'), encoding='utf-8'))


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''), flush=True)


def load(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def run_board(plan, board_state='ok'):
    """Run one fresh FakeEda board (temp dir in test temp).  Returns (gate, fake, br, outdir)."""
    out = tempfile.mkdtemp(prefix='rc28fast_board_')
    fake = FakeEda(plan, board_state=board_state)
    br = run_eda.BoardRun(fake, plan.get('board') or 'board', CFG, out,
                          plan=copy.deepcopy(plan), fresh=True, allow_clear=True)
    with contextlib.redirect_stdout(io.StringIO()):
        g = br.run()
    return g, fake, br, out


def mk(parts, nets, pin_names):
    return {'parts': parts, 'targetNetlist': nets, 'pinNames': pin_names, 'nc': [], 'labels': []}


def main():
    # ------------------------------------------------------------------ A. Board precheck
    check('A1. BOARD_REQUIRED_MESSAGE exact text is present',
          run_eda.BOARD_REQUIRED_MESSAGE == '请先创建 PCB，并在原理图与 PCB 之间建立 Board 关联；未写入任何器件。')
    src_js = open(os.path.join(CANON, 'lib', 'jsgen.py'), encoding='utf-8').read()
    src_run = open(os.path.join(CANON, 'run_eda.py'), encoding='utf-8').read()
    check('A2. jsgen stage_open carries boardCheck; branch is before the first write (clear/place)',
          'async function _boardPrecheck' in src_js and 'boardCheck:boardCheck' in src_js
          and 'BOARD_REQUIRED' in src_js and 'dmt_Project.getCurrentProjectInfo' in src_js)
    check('A3. run_eda checks boardCheck after 00_open and before clear/place; no extra invoke is added',
          "_bc = v0.get('boardCheck')" in src_run and src_run.index("_bc = v0.get('boardCheck')") < src_run.index('stage_clear_batch'),
          'board precheck precedes clear phase')

    g, fake, br, out = run_board(EXAMPLE, 'no_board')
    bdir = os.path.join(out, EXAMPLE.get('board') or 'board')
    check('A4. schematic-only (no Board): BOARD_REQUIRED, only 1 read-only invoke (00_open), 0 writes, no clear/place',
          g.get('errorCode') == 'BOARD_REQUIRED' and fake.calls == ['00_open'] and br.counters['writeInvokes'] == 0
          and br.counters['invokes'] == 1 and not any(c.startswith(('01_clear_', '02_place_', '03_atom_', '04_')) for c in fake.calls),
          'err=%s calls=%s write=%s read=%s' % (g.get('errorCode'), fake.calls, br.counters['writeInvokes'], br.counters['invokes']))
    msg = g.get('failedMessage') or ''
    check('A5. BOARD_REQUIRED message includes the actionable Chinese prompt and the reason detail',
          run_eda.BOARD_REQUIRED_MESSAGE in msg and 'NO_BOARD' in msg, msg[:200])
    err = load(os.path.join(bdir, 'error.json'))
    res = load(os.path.join(bdir, 'result.json'))
    bp = load(os.path.join(bdir, 'board_precheck.json'))
    perf = load(os.path.join(bdir, 'perf.json'))
    check('A6. error.json / result.json / board_precheck.json / perf.json kept; artifacts list the read-only records',
          err.get('code') == 'BOARD_REQUIRED' and res.get('errorCode') == 'BOARD_REQUIRED'
          and bp.get('ok') is False and bp.get('reason') == 'NO_BOARD'
          and 'board_precheck.json' in res.get('artifacts', []) and 'perf.json' in res.get('artifacts', [])
          and res.get('boardPrecheck') and res['boardPrecheck'].get('code') == 'BOARD_REQUIRED'
          and perf['counters']['edaWriteInvokes'] == 0 and perf['counters']['totalInvokes'] == 1
          and res.get('status') == 'FAILED' and res.get('failedProductCount') == 1,
          'artifacts=%s' % [a for a in res.get('artifacts', []) if 'precheck' in a or 'perf' in a])
    snap = fake.history[0][1]
    check('A7. state snapshot after the failed 00_open is empty (nothing was placed/cleared/written)',
          not snap['parts'] and not snap['wires'] and not snap['labels'] and not snap['flags'], 'snapshot empty')

    g2, f2, br2, _ = run_board(EXAMPLE, 'no_pcb')
    bc2 = load(os.path.join(_, EXAMPLE.get('board') or 'board', 'board_precheck.json'))
    check('A8. Board exists + page linked but no PCB -> BOARD_REQUIRED (reason NO_PCB), still 0 writes, only 00_open',
          g2.get('errorCode') == 'BOARD_REQUIRED' and bc2.get('reason') == 'NO_PCB' and f2.calls == ['00_open']
          and br2.counters['writeInvokes'] == 0)
    g3, f3, br3, _ = run_board(EXAMPLE, 'page_not_in_board')
    bc3 = load(os.path.join(_, EXAMPLE.get('board') or 'board', 'board_precheck.json'))
    check('A9. Board has PCB but does not contain this page -> BOARD_REQUIRED (reason PAGE_NOT_IN_BOARD), 0 writes',
          g3.get('errorCode') == 'BOARD_REQUIRED' and bc3.get('reason') == 'PAGE_NOT_IN_BOARD' and br3.counters['writeInvokes'] == 0)
    g4, f4, br4, _ = run_board(EXAMPLE, 'board_error')
    check('A10. read-only project info fails -> BOARD_PRECHECK_UNAVAILABLE (fail closed), 0 writes',
          g4.get('errorCode') == 'BOARD_PRECHECK_UNAVAILABLE' and br4.counters['writeInvokes'] == 0 and f4.calls == ['00_open'])

    g5, f5, br5, _ = run_board(EXAMPLE, 'ok')
    bp5 = load(os.path.join(_, EXAMPLE.get('board') or 'board', 'board_precheck.json'))
    check('A11. with a valid Board/PCB association the run is not blocked by precheck (BOARD_OK, goes past 00_open, gate PASS)',
          bp5.get('ok') is True and bp5.get('code') == 'BOARD_OK' and '00_open' in f5.calls and len(f5.calls) > 1
          and g5.get('errorCode') not in ('BOARD_REQUIRED', 'BOARD_PRECHECK_UNAVAILABLE')
          and g5.get('status') == 'PASS_WITH_BLOCKED',
          'status=%s calls=%d err=%s' % (g5.get('status'), len(f5.calls), g5.get('errorCode')))
    check('A12. default FakeEda returns boardCheck (so existing tests exercise the new read-only path without extra invokes)',
          FakeEda(EXAMPLE)._board_check().get('code') == 'BOARD_OK' and FakeEda(EXAMPLE)._board_check().get('ok') is True)
    # precondition failure is pre-write: fix the Board association and retry the SAME out dir/plan
    retry_out = tempfile.mkdtemp(prefix='rc28fast_retry_')
    fbad = FakeEda(EXAMPLE, board_state='no_board')
    brbad = run_eda.BoardRun(fbad, EXAMPLE.get('board') or 'board', CFG, retry_out,
                             plan=copy.deepcopy(EXAMPLE), fresh=True, allow_clear=True)
    with contextlib.redirect_stdout(io.StringIO()):
        gbad = brbad.run()
    policy_after_bad = os.path.exists(os.path.join(retry_out, EXAMPLE.get('board') or 'board', 'run_policy.json'))
    fgood = FakeEda(EXAMPLE, board_state='ok')
    brgood = run_eda.BoardRun(fgood, EXAMPLE.get('board') or 'board', CFG, retry_out,
                              plan=copy.deepcopy(EXAMPLE), fresh=True, allow_clear=True)
    with contextlib.redirect_stdout(io.StringIO()):
        ggood = brgood.run()
    rp = os.path.join(retry_out, EXAMPLE.get('board') or 'board', 'run_policy.json')
    attempts = (load(rp).get('attempts') if os.path.exists(rp) else []) or []
    check('A13. BOARD_REQUIRED is pre-write and does not burn the single fresh attempt: after adding a Board the SAME out dir/plan retries and passes',
          gbad.get('errorCode') == 'BOARD_REQUIRED' and not policy_after_bad
          and ggood.get('errorCode') != 'POLICY_STOP' and ggood.get('status') == 'PASS_WITH_BLOCKED'
          and [a.get('outcome') for a in attempts] == ['PASS_WITH_BLOCKED'],
          'retry status=%s err=%s' % (ggood.get('status'), ggood.get('errorCode')))

    # ------------------------------------------------------------------ B. net-role graph / polarity
    check('B1. role graph exposes the 5 role classes (GROUND / SUPPLY / OPEN_DRAIN_SINK / SWITCH_NODE / UNKNOWN)',
          set(elecaudit.build_role_graph(FIXED).get('classes', [])) ==
          {'GROUND', 'SUPPLY', 'OPEN_DRAIN_SINK', 'SWITCH_NODE', 'UNKNOWN'})
    r_old = elecaudit.audit(OLD)
    e_old = [e for e in r_old['errors'] if e.get('ref') == 'D2' and e.get('code') == 'POLARITY_REVERSED']
    check('B2. OLD 555: D2.1(A)=CHRG, D2.2(K)=CHGL -> POLARITY_REVERSED (role based, not a name rank)',
          bool(e_old) and not r_old['ok'] and e_old[0].get('anode_role') == 'OPEN_DRAIN_SINK'
          and e_old[0].get('cathode_role') == 'SUPPLY', str(e_old[:1])[:220])
    r_fix = elecaudit.audit(FIXED)
    d2 = [n for n in r_fix['notes'] if n.get('ref') == 'D2' and n.get('code') == 'POLARITY_OK']
    d3 = [n for n in r_fix['notes'] if n.get('ref') == 'D3' and n.get('code') == 'POLARITY_OK']
    check('B3. FIXED 555: D2 -> POLARITY_OK, D3 -> POLARITY_OK; no errors',
          bool(d2) and bool(d3) and r_fix['ok'] and not r_fix['errors'], str([e.get('code') for e in r_fix['errors']]))
    gfix = elecaudit.build_role_graph(FIXED)
    ev_chgl = gfix['evidence'].get('5VCHGL', [])
    check('B4. CHGL supply comes from VIN_5V -> R5 -> CHGL (evidence has resistor R5 viaFrom VIN_5V)',
          gfix['roles']['VIN_5V'] == 'SUPPLY' and gfix['roles']['5VCHGL'] == 'SUPPLY'
          and any(e.get('via') == 'resistor' and e.get('ref') == 'R5' and e.get('viaFrom') == 'VIN_5V' for e in ev_chgl),
          str(ev_chgl)[:200])
    gold = elecaudit.build_role_graph(OLD)
    ev_stbl = gold['evidence'].get('STBL', [])
    check('B5. STBL supply comes from VIN_5V -> R6 -> STBL; STDBY is OPEN_DRAIN_SINK; D3 A=STBL, K=STDBY',
          gold['roles']['STBL'] == 'SUPPLY' and gold['roles']['STDBY'] == 'OPEN_DRAIN_SINK'
          and any(e.get('via') == 'resistor' and e.get('ref') == 'R6' and e.get('viaFrom') == 'VIN_5V' for e in ev_stbl)
          and gold['roles']['CHRG'] == 'OPEN_DRAIN_SINK', str(ev_stbl)[:160])
    # not hardcoded: drop R5 -> CHGL must no longer be SUPPLY and D2 must not report REVERSED
    no_r5 = copy.deepcopy(OLD); no_r5['parts'] = [q for q in no_r5['parts'] if q.get('ref') != 'R5']
    g_no_r5 = elecaudit.build_role_graph(no_r5)
    r_no_r5 = elecaudit.audit(no_r5)
    d2_un = [w for w in r_no_r5['warnings'] if w.get('ref') == 'D2' and w.get('code') == 'POLARITY_UNVERIFIED']
    check('B6. CHGL is NOT hardcoded: removing R5 makes CHGL UNKNOWN and D2 UNVERIFIED (not REVERSED, not OK)',
          g_no_r5['roles'].get('CHGL') == 'UNKNOWN' and bool(d2_un)
          and not any(e.get('ref') == 'D2' and e.get('code') == 'POLARITY_REVERSED' for e in r_no_r5['errors']),
          'role=%s warn=%s errs=%s' % (g_no_r5['roles'].get('CHGL'), [w.get('code') for w in d2_un], [e.get('code') for e in r_no_r5['errors']][:3]))
    r_neg = elecaudit.audit(NEG)
    check('B7. negative fixture (rc26 plan with D2 reversed): POLARITY_REVERSED for D2, no false OK',
          any(e.get('ref') == 'D2' and e.get('code') == 'POLARITY_REVERSED' for e in r_neg['errors']))

    # supply propagates ONLY through two-pin resistors
    role_plan = mk(
        [{'ref': 'R1', 'value': '1k'}, {'ref': 'C1', 'value': '100nF'}, {'ref': 'D1', 'value': 'SS34'},
         {'ref': 'Q1', 'value': 'NMOS'}, {'ref': 'U1', 'value': 'IC'}],
        {'R1.1': 'VIN_5V', 'R1.2': 'RES_SIDE', 'C1.1': 'VIN_5V', 'C1.2': 'CAP_SIDE',
         'D1.1': 'VIN_5V', 'D1.2': 'DIODE_SIDE', 'Q1.1': 'VIN_5V', 'Q1.2': 'MOS_SIDE', 'Q1.3': 'GND',
         'U1.1': 'VIN_5V', 'U1.2': 'IC_SIDE', 'U1.3': 'SW', 'U1.4': 'CHRG_NET', 'U1.5': 'UNKNOWN_NET'},
        {'R1': {'1': '1', '2': '2'}, 'C1': {'1': '1', '2': '2'}, 'D1': {'1': 'A', '2': 'K'},
         'Q1': {'1': 'G', '2': 'D', '3': 'S'}, 'U1': {'1': '1', '2': '2', '3': '3', '4': 'CHRG', '5': '5'}})
    gr = elecaudit.build_role_graph(role_plan)
    roles = gr['roles']
    check('B8. SUPPLY propagates ONLY through a two-pin resistor: R1 -> RES_SIDE is SUPPLY; C/D/Q/IC sides stay UNKNOWN',
          roles.get('RES_SIDE') == 'SUPPLY' and roles.get('CAP_SIDE') == 'UNKNOWN' and roles.get('DIODE_SIDE') == 'UNKNOWN'
          and roles.get('MOS_SIDE') == 'UNKNOWN' and roles.get('IC_SIDE') == 'UNKNOWN',
          str({k: roles.get(k) for k in ('RES_SIDE', 'CAP_SIDE', 'DIODE_SIDE', 'MOS_SIDE', 'IC_SIDE')}))
    check('B9. role seeds: GND->GROUND, SW->SWITCH_NODE, CHRG pinName->OPEN_DRAIN_SINK, unknown custom net->UNKNOWN',
          roles.get('GND') == 'GROUND' and roles.get('SW') == 'SWITCH_NODE' and roles.get('CHRG_NET') == 'OPEN_DRAIN_SINK'
          and roles.get('UNKNOWN_NET') == 'UNKNOWN')

    # unknown net names -> UNVERIFIED warning, never guessed
    unk = mk([{'ref': 'D9', 'value': 'LED RED'}, {'ref': 'U1', 'value': 'IC'}],
             {'D9.1': 'AAA', 'D9.2': 'BBB', 'U1.1': 'AAA'},
             {'D9': {'1': 'A', '2': 'K'}, 'U1': {'1': 'X'}})
    r_unk = elecaudit.audit(unk)
    u = [w for w in r_unk['warnings'] if w.get('ref') == 'D9' and w.get('code') == 'POLARITY_UNVERIFIED']
    check('B10. custom net names that cannot decide the role -> POLARITY_UNVERIFIED warning only (no error, no guessed OK)',
          bool(u) and r_unk['ok'] and r_unk['unverified'] and u[0].get('anode_role') == 'UNKNOWN'
          and not any(n.get('ref') == 'D9' and n.get('code') == 'POLARITY_OK' for n in r_unk['notes']),
          str(u[:1])[:200])

    # repeated audit on the same plan -> identical result, role graph built only once (cache)
    elecaudit.clear_role_cache()
    before = elecaudit.role_graph_stats()['builds']
    a1 = elecaudit.audit(FIXED)
    a2 = elecaudit.audit(FIXED)
    st = elecaudit.role_graph_stats()
    check('B11. same plan audited twice -> identical result; role graph built ONCE (cache hit), not rebuilt',
          a1.get('netRoles') == a2.get('netRoles') and st['builds'] - before == 1 and st['cacheHits'] >= 1,
          'builds=%d hits=%d' % (st['builds'] - before, st['cacheHits']))

    # unverified -> gate PASS_WITH_BLOCKED -> product COMPLETE_WITH_BLOCKED (end-to-end FakeEda run)
    p = copy.deepcopy(F407)
    p['pinNames'] = {'D1': {'1': 'A', '2': 'K'}}     # D1: LED(net) -> GND, value empty => role UNKNOWN -> UNVERIFIED
    p['meta']['planHash'] = plancheck.plan_hash(p)
    iss, stats = plancheck.validate_plan(p)
    check('B12. UNVERIFIED polarity is not a validate error (0 issues); stats.elecUnverified records it',
          iss == [] and len(stats.get('elecUnverified') or []) == 1, 'issues=%s unverified=%s' % (iss[:2], stats.get('elecUnverified')))
    g_unk, fake_u, br_u, out_u = run_board(p, 'ok')
    check('B13. end-to-end with unresolved LED role: gate PASS_WITH_BLOCKED, productStatus COMPLETE_WITH_BLOCKED (never COMPLETE)',
          g_unk.get('status') == 'PASS_WITH_BLOCKED' and g_unk.get('productStatus') == 'COMPLETE_WITH_BLOCKED'
          and br_u.ck.get('productStatus') == 'COMPLETE_WITH_BLOCKED'
          and any(str(x).startswith('ELEC_POLARITY_UNVERIFIED:') for x in (g_unk.get('selection_blocked') or []))
          and g_unk.get('electricalUnverified'),
          'status=%s product=%s blocked=%s' % (g_unk.get('status'), g_unk.get('productStatus'), (g_unk.get('selection_blocked') or [])[:3]))

    # Review-fix regressions: a REAL LED with unknown anode role must not be guessed OK merely
    # because its cathode is GND.  The older B13 used an empty-valued diode and did not enter this branch.
    real_unknown = mk([{'ref': 'D9', 'value': 'LED RED'}],
                      {'D9.1': 'CUSTOM_LOGIC', 'D9.2': 'GND'},
                      {'D9': {'1': 'A', '2': 'K'}})
    r_real_unknown = elecaudit.audit(real_unknown)
    u_real = [w for w in r_real_unknown['warnings'] if w.get('ref') == 'D9' and w.get('code') == 'POLARITY_UNVERIFIED']
    check('B14. real LED A=UNKNOWN / K=GROUND -> UNVERIFIED, never POLARITY_OK',
          bool(u_real) and r_real_unknown['netRoles'].get('CUSTOM_LOGIC') == 'UNKNOWN'
          and not any(n.get('ref') == 'D9' and n.get('code') == 'POLARITY_OK' for n in r_real_unknown['notes']),
          str(u_real[:1])[:220])

    p_led = copy.deepcopy(F407)
    for _part in p_led['parts']:
        if _part.get('ref') == 'D1':
            _part['value'] = 'LED RED'
    # F407 normally has 3V3 -> R3 -> LED.  Withhold R3's complete two-pin evidence so the
    # supply role cannot be proved; this is an unknown-evidence test, not a false reverse case.
    p_led['pinNames'] = {'D1': {'1': 'A', '2': 'K'}, 'R3': {'1': '1'}}
    p_led['meta']['planHash'] = plancheck.plan_hash(p_led)
    iss_led, stats_led = plancheck.validate_plan(p_led)
    g_led, _fake_led, _br_led, _out_led = run_board(p_led, 'ok')
    check('B15. end-to-end REAL LED unknown anode -> COMPLETE_WITH_BLOCKED (not COMPLETE)',
          iss_led == [] and len(stats_led.get('elecUnverified') or []) == 1
          and g_led.get('status') == 'PASS_WITH_BLOCKED'
          and g_led.get('productStatus') == 'COMPLETE_WITH_BLOCKED',
          'issues=%s status=%s product=%s' % (iss_led[:2], g_led.get('status'), g_led.get('productStatus')))

    generic = mk([{'ref': 'D9', 'value': 'LED RED'}, {'ref': 'U1', 'value': 'GENERIC MCU'}],
                 {'D9.1': 'VIN_5V', 'D9.2': 'CUSTOM_INT', 'U1.1': 'CUSTOM_INT'},
                 {'D9': {'1': 'A', '2': 'K'}, 'U1': {'1': 'INT'}})
    r_generic = elecaudit.audit(generic)
    check('B16. generic INT pin is not assumed open-drain; LED stays UNVERIFIED',
          r_generic['netRoles'].get('CUSTOM_INT') == 'UNKNOWN'
          and any(w.get('ref') == 'D9' and w.get('code') == 'POLARITY_UNVERIFIED' for w in r_generic['warnings'])
          and not any(n.get('ref') == 'D9' and n.get('code') == 'POLARITY_OK' for n in r_generic['notes']),
          str(r_generic.get('netRoles'))[:180])

    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v327_board_supply (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    try:
        json.dump({'suite': 'test_v327_board_supply.py', 'version': 'v3.28.2-review', 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(ROOT, 'logs', 'test_v327_board_supply-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
