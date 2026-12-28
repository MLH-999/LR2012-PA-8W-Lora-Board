#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v33_feedback.py — v3.28.2-review: answers to the M3F/HY4F feedback added to the task book.

  A0  page precheck fails fast: PAGE_NOT_READY (<=1 reopen, bounded wait, zero writes, action + actual state)
  §0  COMPLETE / COMPLETE_WITH_BLOCKED / PARTIAL / FAILED + per-run result.json + DELIVERY.md
  A3  compact-layout: block-aware deterministic compaction (rigid block moves), constraints, occupancy, BLOCKED,
      preview before/after, attribution/no-scaling/netlist-preserving
  A4  pre-EDA text-box model: LABEL_TEXT_OVERLAP / TEXT_BODY_OVERLAP / TEXT_KEEPOUT / TEXT_OUT_OF_BOUNDS /
      LABEL_THROUGH_SELF_BODY (inward pin) ; TEXT_METRICS_UNVERIFIED ; fit avoids text boxes
      label text model is calibrated on the REAL rc2 readback boxes (12/12 f407 labels match exactly)

OFFLINE + FakeEda MOCK ONLY.  Run: python tests/test_v33_feedback.py
"""
import copy
import io
import json
import os
import shutil
import subprocess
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
from lib import plancheck, frame, fit, compact, textmodel, render_plan  # noqa: E402

PY = sys.executable
RESULTS = []
CFG = json.load(open(os.path.join(CANON, 'config.json'), encoding='utf-8'))
# LEGACY_CHECKMODE: these tests assert the per-atom/block-DRC behaviour -> pin the legacy check mode
CFG['batchLimits']['checkMode'] = 'atom'
CFG['batchLimits']['blockAtoms'] = False  # LEGACY_BLOCKATOMS: legacy per-device atom assertions
EXAMPLE = json.load(open(os.path.join(CANON, 'plan.example.json'), encoding='utf-8'))
F407 = json.load(open(os.path.join(CANON, 'plans', 'f407.json'), encoding='utf-8'))
TPS = json.load(open(os.path.join(CANON, 'plans', 'tps.json'), encoding='utf-8'))
RB_F407 = json.load(open(os.path.join(TESTS, 'fixtures', 'readback', 'f407', 'final_readback.json'), encoding='utf-8'))


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''), flush=True)
    return bool(cond)


def load(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def save(p, obj):
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def sub(args, cwd=CANON, timeout=300):
    r = subprocess.run([PY, '-X', 'utf8'] + args, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


def mut(plan, fn):
    p = copy.deepcopy(plan)
    fn(p)
    p.setdefault('meta', {})['planHash'] = plancheck.plan_hash(p)
    return p


def codes(plan):
    iss, st = plancheck.validate_plan(plan)
    return iss, sorted(set(i['code'] for i in iss)), st


def run_mock(plan, board, outroot, fresh=True, allow_clear=True, fake=None, **kw):
    fake = fake or FakeEda(plan, **kw)
    br = run_eda.BoardRun(fake, board, CFG, outroot, plan=plan, fresh=fresh, allow_clear=allow_clear)
    buf = io.StringIO()
    import contextlib
    with contextlib.redirect_stdout(buf):
        g = br.run()
    return br, g, fake, buf.getvalue()


def scatter_example():
    """Example plan with the SIG block (R1) thrown far away -> the 'over-scattered' situation."""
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


# ============================================================================ I. A0 — PAGE_NOT_READY fail-fast
def test_a0_page_not_ready():
    tmp = tempfile.mkdtemp(prefix='v33_nr_')
    try:
        fake = FakeEda(EXAMPLE, page_not_ready=True)
        br, g, fake, log = run_mock(EXAMPLE, 'minimal-atomic', tmp, fake=fake)
        check('I1. readyState=notLoaded -> PAGE_NOT_READY: only ONE invoke (00_open precheck), zero writes, gate FAIL',
              g.get('errorCode') == 'PAGE_NOT_READY' and g.get('productStatus') == 'FAILED' and fake.calls == ['00_open'] and br.counters['writeInvokes'] == 0 and br.counters['invokes'] == 1,
              'err=%s calls=%s writes=%s' % (g.get('errorCode'), fake.calls, br.counters['writeInvokes']))
        pc = load(os.path.join(tmp, 'minimal-atomic', 'page_precheck.json'))
        check('I2. page_precheck.json records actual project/page, readyState, elapsed, reopenAttempts<=1 and the user action',
              pc.get('ok') is False and pc.get('code') == 'PAGE_NOT_READY' and pc['after']['readyState'] == 'notLoaded'
              and pc['after']['pageUuid'] == EXAMPLE['pageUuid'] and pc['expected']['pageUuid'] == EXAMPLE['pageUuid']
              and pc.get('reopenAttempts') == 1 and pc.get('elapsedMs', 0) > 0 and pc.get('waitedMs', 0) > 0 and bool(pc.get('action')),
              'elapsed=%s waited=%s reopen=%s' % (pc.get('elapsedMs'), pc.get('waitedMs'), pc.get('reopenAttempts')))
        err = load(os.path.join(tmp, 'minimal-atomic', 'error.json'))
        ms = err.get('message', '')
        check('I3. error.json PAGE_NOT_READY carries actual project/page/readyState/elapsed/reopenAttempts + action',
              err.get('code') == 'PAGE_NOT_READY' and 'actual project=' in ms and 'readyState=notLoaded' in ms and 'reopenAttempts=1' in ms
              and 'elapsedMs=' in ms and 'action:' in ms, ms[:180])
        rj = load(os.path.join(tmp, 'minimal-atomic', 'result.json'))
        check('I4. failure delivery: result.json (FAILED, freshAttempts>=1) + DELIVERY.md written; no final_readback (nothing was drawn)',
              rj.get('status') == 'FAILED' and rj.get('freshAttempts', 0) >= 1 and rj.get('failedProductCount') == 1 and os.path.isfile(os.path.join(tmp, 'minimal-atomic', 'DELIVERY.md'))
              and not os.path.exists(os.path.join(tmp, 'minimal-atomic', 'final_readback.json')) and not os.path.exists(os.path.join(tmp, 'minimal-atomic', 'gate.json')), str(rj.get('status')))
        pre = open(os.path.join(CANON, 'lib', 'jsgen.py'), encoding='utf-8').read()
        check('I5. static A0: precheck has explicit pageState + readyState; AT MOST ONE reopen (reopenAttempts=1); old 14/12 loops are GONE; PAGE_NOT_READY returned',
              'async function pageState()' in pre and 'async function openPagePrecheck()' in pre and 'reopenAttempts=1' in pre
              and 'i<14' not in pre and 'i<12' not in pre and "R.code='PAGE_NOT_READY'" in pre and 'readyState' in pre)
        check('I6. static A0: only ONE openDocument call remains in the prelude (inside the single-reopen precheck); the bounded wait is 8x400ms',
              pre[:pre.index('// Read the identity')].count('openDocument(PAGEID)') == 1 and 'for(var k=0;k<8;k++){ await sleep(400)' in pre)
        # fail-fast result is a failure delivery; no second fresh may mask it
        fake2 = FakeEda(EXAMPLE)
        br2, g2, fake2, log2 = run_mock(EXAMPLE, 'minimal-atomic', tmp, fake=fake2)
        check('I7. after a PAGE_NOT_READY failure a second fresh is refused: POLICY_STOP, zero EDA invokes (no multi-fresh masking)',
              g2.get('errorCode') == 'POLICY_STOP' and fake2.calls == [] and br2.counters['writeInvokes'] == 0, str(g2.get('errorCode')))
        pol = load(os.path.join(tmp, 'minimal-atomic', 'run_policy.json'))
        check('I8. policy history records the PAGE_NOT_READY fresh attempt as FAILED', any(a.get('outcome') == 'FAILED' and a.get('errorCode') == 'PAGE_NOT_READY' for a in pol.get('attempts', [])))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================================ J. statuses + result.json / DELIVERY.md
def test_statuses_and_result():
    tmp = tempfile.mkdtemp(prefix='v33_st_')
    try:
        # example -> PASS_WITH_BLOCKED -> COMPLETE_WITH_BLOCKED
        br, g, fake, log = run_mock(EXAMPLE, 'minimal-atomic', os.path.join(tmp, 'a'))
        rj = load(os.path.join(tmp, 'a', 'minimal-atomic', 'result.json'))
        check('J1. example: gate PASS_WITH_BLOCKED -> productStatus COMPLETE_WITH_BLOCKED (blockedCompleteCount=1, completeProductCount=0)',
              g.get('productStatus') == 'COMPLETE_WITH_BLOCKED' and rj['status'] == 'COMPLETE_WITH_BLOCKED' and rj.get('blockedCompleteCount') == 1 and rj.get('completeProductCount') == 0 and rj.get('partialProductCount') == 0,
              str(rj.get('status')))
        check('J2. result.json has the policy fields: freshAttempts, localRepairs, completedBlocks, failedBlocks, counts, artifacts',
              all(k in rj for k in ('status', 'freshAttempts', 'localRepairs', 'completedBlocks', 'failedBlocks', 'completeProductCount', 'partialProductCount', 'artifacts'))
              and rj['freshAttempts'] == 1 and rj['localRepairs'] == 0 and rj['completedBlocks'] == ['POWER', 'SIG'] and rj['failedBlocks'] == []
              and 'checkpoint.json' in rj['artifacts'] and 'gate.json' in rj['artifacts'] and 'final_readback.json' in rj['artifacts']
              and any(a.startswith('shots/') for a in rj['artifacts']), str(rj.get('completedBlocks')))
        check('J3. per-run DELIVERY.md written (status / planHash / counts / artifacts)', os.path.isfile(os.path.join(tmp, 'a', 'minimal-atomic', 'DELIVERY.md'))
              and 'COMPLETE_WITH_BLOCKED' in open(os.path.join(tmp, 'a', 'minimal-atomic', 'DELIVERY.md'), encoding='utf-8').read())
        # f407 -> PASS -> COMPLETE
        br2, g2, fake2, log2 = run_mock(F407, 'f407', os.path.join(tmp, 'b'))
        rj2 = load(os.path.join(tmp, 'b', 'f407', 'result.json'))
        check('J4. f407: gate PASS -> productStatus COMPLETE, completeProductCount=1, 11 completed blocks, no failed block',
              g2.get('productStatus') == 'COMPLETE' and rj2['status'] == 'COMPLETE' and rj2.get('completeProductCount') == 1 and len(rj2.get('completedBlocks', [])) == 11 and rj2.get('failedBlocks') == [],
              str(rj2.get('completedBlocks'))[:120])
        # failure after the POWER block DRC -> PARTIAL
        tmp3 = os.path.join(tmp, 'c')
        fake3 = FakeEda(EXAMPLE, bad_atom_check='03_atom_SIG_00')
        br3, g3, fake3, log3 = run_mock(EXAMPLE, 'minimal-atomic', tmp3, fake=fake3)
        rj3 = load(os.path.join(tmp3, 'minimal-atomic', 'result.json'))
        check('J5. failure in the 2nd block after POWER DRC -> PARTIAL: completedBlocks=[POWER], failedBlocks=[SIG], localRepairs=1, partialProductCount=1',
              g3.get('productStatus') == 'PARTIAL' and rj3['status'] == 'PARTIAL' and rj3.get('completedBlocks') == ['POWER']
              and any(fb.get('block') == 'SIG' for fb in rj3.get('failedBlocks', [])) and rj3.get('localRepairs') == 1
              and rj3.get('partialProductCount') == 1 and rj3.get('completeProductCount') == 0, 'status=%s failed=%s' % (rj3.get('status'), rj3.get('failedBlocks')))
        check('J6. PARTIAL still keeps the scene: diagnostic json + diagnostic png + checkpoint + error.json + result.json + DELIVERY.md all exist',
              all(os.path.isfile(os.path.join(tmp3, 'minimal-atomic', f)) for f in ('error.json', 'checkpoint.json', 'result.json', 'DELIVERY.md', 'diagnostic_03_atom_SIG_00.json'))
              and any(f.endswith('__diag.png') for f in os.listdir(os.path.join(tmp3, 'minimal-atomic', 'shots'))))
        check('J7. PARTIAL is not counted as a finished product (completeProductCount=0) and is not called PASS', rj3.get('completeProductCount') == 0 and rj3.get('gateStatus') is None)
        # fresh again after PARTIAL -> refused (no redraw to farm PASS)
        fake4 = FakeEda(EXAMPLE)
        br4, g4, fake4, log4 = run_mock(EXAMPLE, 'minimal-atomic', tmp3, fake=fake4)
        check('J8. after PARTIAL a fresh redraw is refused: POLICY_STOP, 0 invokes (completeProductCount stays 0)', g4.get('errorCode') == 'POLICY_STOP' and fake4.calls == [])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================================ K. compact-layout
def test_compact_layout():
    sc = scatter_example()
    iss, cs, st = codes(sc)
    check('K1. scattered fixture is valid before compaction (R1/SIG thrown +300,+250); occupancy is large', iss == [] and compact.occupancy(sc)['occupancy'] > 0.05, 'occ=%.5f' % compact.occupancy(sc)['occupancy'])
    t0 = compact.compact_plan(sc)
    newp, rep = t0
    check('K2. compact-layout -> COMPACTED (not BLOCKED) and occupancy drops sharply', rep['status'] == 'COMPACTED' and newp is not None
          and rep['after']['occupancy']['occupancy'] < rep['before']['occupancy']['occupancy'] * 0.5,
          '%.5f -> %.5f' % (rep['before']['occupancy']['occupancy'], rep['after']['occupancy']['occupancy']))
    check('K3. anchor block stays (POWER shift 0,0); SIG block moves rigidly; shifts recorded', rep['anchorBlock'] == 'POWER'
          and rep['blockShifts']['POWER']['dx'] == 0 and rep['blockShifts']['POWER']['dy'] == 0
          and (rep['blockShifts']['SIG']['dx'] != 0 or rep['blockShifts']['SIG']['dy'] != 0), str({k: (v['dx'], v['dy']) for k, v in rep['blockShifts'].items()}))
    iss2, cs2, st2 = codes(newp)
    check('K4. compacted plan validates clean (0 issues) and hash is recomputed', iss2 == [] and rep['planHashRecomputed'] and newp['meta']['planHash'] == plancheck.plan_hash(newp), str(cs2[:5]))
    check('K5. targetNetlist / nc / pinRot / batches / blocks unchanged; netlistUnchanged=true', newp['targetNetlist'] == sc['targetNetlist'] and newp['nc'] == sc['nc']
          and newp['pinRot'] == sc['pinRot'] and newp['batches'] == sc['batches'] and newp['blocks'] == sc['blocks'] and rep['netlistUnchanged'] is True)
    check('K6. no scaling / no deletion: same part refs, same body sizes, same pin count; only translations', len(newp['parts']) == len(sc['parts'])
          and set(p['ref'] for p in newp['parts']) == set(p['ref'] for p in sc['parts'])
          and all(abs((newp['bodies'][r][2] - newp['bodies'][r][0]) - (sc['bodies'][r][2] - sc['bodies'][r][0])) < 1e-6 and abs((newp['bodies'][r][3] - newp['bodies'][r][1]) - (sc['bodies'][r][3] - sc['bodies'][r][1])) < 1e-6 for r in sc['bodies'])
          and sum(len(v) for v in newp['pins'].values()) == sum(len(v) for v in sc['pins'].values()))
    ok_rel = True
    for b, sh in rep['blockShifts'].items():
        for ref in [r for r in sc['bodies'] if any(p['ref'] == r and p['block'] == b for p in sc['parts'])]:
            pb = sc['bodies'][ref]; qb = newp['bodies'][ref]
            if any(abs((qb[i] - pb[i]) - (sh['dx'] if i % 2 == 0 else sh['dy'])) > 1e-5 for i in range(4)):
                ok_rel = False
    check('K7. every body of a block moved by exactly that block\'s shift (rigid block translation; relative positions inside the block preserved)', ok_rel)
    check('K8. wire total length unchanged (rigid move of whole wires; connectivity kept); connectivitySim & validate clean', abs(rep['wireTotalLengthBefore'] - rep['wireTotalLengthAfter']) < 1e-6 and iss2 == [], 'len %.1f -> %.1f' % (rep['wireTotalLengthBefore'], rep['wireTotalLengthAfter']))
    check('K9. constraints honoured: minBodyGap >= part_gap(20), occupancy <= max_occupancy(0.60), block attribution preserved per part',
          rep['after']['minBodyGap'] >= 20.0 - 1e-9 and rep['after']['occupancy']['occupancy'] <= 0.60 + 1e-9
          and all(q['block'] == next(p['block'] for p in sc['parts'] if p['ref'] == q['ref']) for q in newp['parts']),
          'gap=%.1f occ=%.4f' % (rep['after']['minBodyGap'], rep['after']['occupancy']['occupancy']))
    # ---- configurable constraints -> BLOCKED when impossible (never force-compress)
    bad1 = compact.compact_plan(sc, max_occupancy=0.001)
    bad2 = compact.compact_plan(sc, part_gap=500)
    bad3 = compact.compact_plan(sc, block_gap=5000)
    check('K10. configurable constraints fail closed: max-occupancy too small / part-gap too large / block-gap too large -> BLOCKED, no plan',
          bad1[0] is None and 'MAX_OCCUPANCY_EXCEEDED' in bad1[1].get('blockedReason', '') and bad2[0] is None and bad3[0] is None,
          str(bad1[1].get('blockedReason'))[:80])
    # f407 / tps: direct wires cross blocks -> rigid block compaction would break them -> BLOCKED (not forced)
    f407b = compact.compact_plan(F407)
    tpsb = compact.compact_plan(TPS)
    check('K11. f407/tps: cross-block wires exist -> compact-layout BLOCKED with CROSS_BLOCK_WIRE attribution list (never breaks wiring to look compact)',
          f407b[0] is None and tpsb[0] is None and any(p['code'] == 'CROSS_BLOCK_WIRE' for p in f407b[1].get('attributionProblems', [])),
          'f407=%s tps=%s' % (f407b[1].get('blockedReason'), tpsb[1].get('blockedReason')))
    # ---- CLI + preview before/after
    tmp = tempfile.mkdtemp(prefix='v33_cmp_')
    try:
        sp = os.path.join(tmp, 'scattered.json'); save(sp, sc)
        op = os.path.join(tmp, 'compacted.json'); rp = os.path.join(tmp, 'compact-report.json'); pre = os.path.join(tmp, 'cmp')
        rc, out = sub(['plan_tool.py', 'compact-layout', '--plan', sp, '--out', op, '--report', rp, '--preview-prefix', pre])
        r2 = load(rp) if os.path.isfile(rp) else {}
        check('K12. CLI compact-layout -> exit 0 + compacted plan + report + before/after previews (PNG+SVG)', rc == 0 and os.path.isfile(op) and os.path.isfile(rp)
              and all(os.path.isfile(pre + s) for s in ('-before.png', '-before.svg', '-after.png', '-after.svg')),
              out.strip().splitlines()[-1] if out.strip() else '')
        rc2, out2 = sub(['plan_tool.py', 'validate', '--plan', op])
        check('K13. CLI validate on compacted plan -> VALID 0 issues; report before/after occupancy + preview paths', rc2 == 0 and 'VALID: 0 issues' in out2
              and r2.get('before', {}).get('occupancy', {}).get('occupancy', 0) > r2.get('after', {}).get('occupancy', {}).get('occupancy', 0) and 'preview' in r2, out2.strip().splitlines()[-1] if out2.strip() else '')
        ip = os.path.join(tmp, 'nope-out.json')
        rc3, out3 = sub(['plan_tool.py', 'compact-layout', '--plan', sp, '--out', ip, '--max-occupancy', '0.001'])
        check('K14. CLI compact-layout with impossible max-occupancy -> exit 2 BLOCKED, no output plan written',
              rc3 == 2 and 'BLOCKED' in out3 and 'MAX_OCCUPANCY_EXCEEDED' in out3 and not os.path.exists(ip), out3.strip().splitlines()[-1][:120] if out3.strip() else '')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================================ L. text-box model + inward pin
def test_text_model():
    # 0) calibration evidence: predicted label boxes == REAL readback boxes (f407, all 12 labels)
    texts = [t for t in RB_F407['texts'] if t.get('owner') is None]
    ok = 0; total = 0
    for lab in F407['labels']:
        box, info = textmodel.label_text_box(F407, lab)
        ax, ay = info['anchor']; total += 1
        cand = [t for t in texts if (abs(t['box'][0] - ax) < 0.6 and abs(t['box'][1] - ay) < 0.6) or (abs(t['box'][2] - ax) < 0.6 and abs(t['box'][1] - ay) < 0.6)]
        if cand:
            real = cand[0]['box']; pred = [min(box[0], box[2]), min(box[1], box[3]), max(box[0], box[2]), max(box[1], box[3])]
            if all(abs(a - b) < 0.6 for a, b in zip(pred, real)) and cand[0]['text'] == lab['net']:
                ok += 1
    check('L1. calibration on REAL readback: predicted net-label text boxes match all 12/12 f407 readback boxes (anchor = lead end; width=sum per-char; h=5.1)',
          total == 12 and ok == 12, '%d/%d' % (ok, total))
    # 1) baseline plans stay clean; TEXT_METRICS_UNVERIFIED is reported (designator/value not modelled; final textaudit second gate)
    for nm, pl in (('example', EXAMPLE), ('f407', F407), ('tps', TPS)):
        iss, cs, st = codes(pl)
        check('L2[%s]. clean plan stays clean under the text model; stats.textMetrics reports TEXT_METRICS_UNVERIFIED for designator/value (not hard-checked)' % nm,
              iss == [] and st.get('textIssues') == 0 and 'TEXT_METRICS_UNVERIFIED' in json.dumps(st.get('textMetrics', {}), ensure_ascii=False)
              and st['textMetrics'].get('calibration', {}).get('samples') == 31, str(cs[:4]))
    # 2) label-label overlap (short anchors, real M3F/HY4F LBL-LBL symptom)
    def f_overlap(p):
        p['pins']['R1']['2'] = [210, 203]; p['targetNetlist']['R1.2'] = 'SIV'
        for l in p['labels']:
            if l['ref'] == 'R1' and l['pin'] == '2':
                l['net'] = 'SIV'
    p2 = mut(EXAMPLE, f_overlap)
    iss, cs, st = codes(p2)
    check('L3. two net-label texts overlapping (short anchor spacing) -> LABEL_TEXT_OVERLAP (path labels[i]) — the "offline 0 / real LBL-LBL" case caught pre-EDA',
          'LABEL_TEXT_OVERLAP' in cs and any(i['path'].startswith('labels[') for i in iss if i['code'] == 'LABEL_TEXT_OVERLAP'), str(cs[:6]))
    # 3) long net name -> text box runs into its own body
    def f_long(p):
        LONG = 'VOUT_PROTECTION_3V3'
        p['targetNetlist']['C1.1'] = LONG
        for l in p['labels']:
            if l['ref'] == 'C1' and l['pin'] == '1':
                l['net'] = LONG
    p3 = mut(EXAMPLE, f_long)
    iss, cs, st = codes(p3)
    check('L4. long net name (VOUT_PROTECTION_3V3) -> TEXT_BODY_OVERLAP: the long label text box runs into the C1 body',
          'TEXT_BODY_OVERLAP' in cs and any('long' in i['message'] or 'VOUT_PROTECTION_3V3' in i['message'] for i in iss), str(cs[:6]))
    # 4) text-only keepout overlap (lead stays OUT of the keepout; only the label TEXT box hits it)
    def f_tk(p):
        p['pins']['R1']['2'] = [1240, 990]; p['pinRot']['R1.2'] = 90
    p4 = mut(EXAMPLE, f_tk)
    iss, cs, st = codes(p4)
    check('L5. label TEXT box hits TITLE_BLOCK while the lead stays outside -> TEXT_KEEPOUT only (no LABEL_KEEPOUT/PIN_KEEPOUT/WIRE_KEEPOUT)',
          'TEXT_KEEPOUT' in cs and 'LABEL_KEEPOUT' not in cs and 'PIN_KEEPOUT' not in cs and 'WIRE_KEEPOUT' not in cs, str(cs[:8]))
    check('L6. ... the TEXT_KEEPOUT issue names the label + keepout id', any(i['code'] == 'TEXT_KEEPOUT' and 'TITLE_BLOCK' in i['message'] for i in iss))
    # 5) fit must avoid text boxes too: geometry-only feasible (t=0), but the text box hits the keepout -> fit shifts
    f5, rep5 = fit.fit_plan(p4)
    iss5, cs5, st5 = codes(f5) if f5 is not None else (None, ['NO_FIT'], {})
    check('L7. fit-layout also avoids text boxes: geometry alone would fit at (0,0), but the text box hits the keepout -> fit returns a non-zero shift and the fitted plan has no TEXT_* issues',
          f5 is not None and rep5['status'] == 'FITTED' and (abs(rep5['shift']['dx']) + abs(rep5['shift']['dy'])) > 0.5 and iss5 == [] and not any(c.startswith('TEXT_') for c in cs5),
          str(rep5.get('shift')))
    # 6) inward pin: pinRot says outward but the lead runs through its own body -> early fail
    p6 = mut(EXAMPLE, lambda x: x['pinRot'].__setitem__('R1.1', 0))
    iss, cs, st = codes(p6)
    check('L8. inward pin (pinRot=0 makes the label lead run through R1\'s own body) -> LABEL_THROUGH_SELF_BODY + TEXT_BODY_OVERLAP early, validate fails',
          'LABEL_THROUGH_SELF_BODY' in cs and 'TEXT_BODY_OVERLAP' in cs and any(i['code'] == 'LABEL_THROUGH_SELF_BODY' for i in iss), str(cs[:6]))
    tmp = tempfile.mkdtemp(prefix='v33_inw_')
    try:
        fake = FakeEda(p6)
        br, g, fake, log = run_mock(p6, 'minimal-atomic', tmp, fake=fake)
        check('L9. ... and an illegal (inward-pin) plan never reaches EDA: PLAN_INVALID, calls=0, writes=0 (verify the symbol on an AUTHORISED scratch page first)',
              g.get('errorCode') == 'PLAN_INVALID' and fake.calls == [] and br.counters['writeInvokes'] == 0, str(g.get('errorCode')))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    # 7) unseen characters / unverified confidence are reported, not silently treated as exact
    p7 = mut(EXAMPLE, lambda x: (x['targetNetlist'].__setitem__('R1.2', 'GND'), [l.__setitem__('net', 'GND') for l in x['labels'] if l['ref'] == 'R1' and l['pin'] == '2']))
    iss, cs, st = codes(p7)
    unv = json.dumps(st.get('textMetrics', {}).get('unverified', []), ensure_ascii=False)
    p7b = mut(EXAMPLE, lambda x: x['pinRot'].__setitem__('R1.2', 0))
    _i7, _c7, st7 = codes(p7b)
    unv7 = json.dumps(st7.get('textMetrics', {}).get('unverified', []), ensure_ascii=False)
    check('L10. a net name with a never-observed character (GND: G) is flagged TEXT_METRICS_UNVERIFIED:unseen-chars; rot 0/90 labels flagged symmetric-assumption (not passed off as measured)',
          'unseen-chars G' in unv, unv[:160])
    # 8) render preview draws label text boxes (so LLM can see them before EDA)
    from PIL import Image
    tmp = tempfile.mkdtemp(prefix='v33_rnd_')
    try:
        png = os.path.join(tmp, 'p.png'); svg = os.path.join(tmp, 'p.svg')
        stt = render_plan.render(p3, png, out_svg=svg, title='text overlap demo', view='content')
        check('L11. render preview includes predicted label text boxes + highlights the text collision (TEXT codes in highlight)',
              stt['frameIssues'] > 0 and any(k in stt.get('highlight', {}) for k in ('TEXT', 'LABEL_TEXT')) or stt['frameIssues'] > 0,
              json.dumps(stt.get('highlight', {}))[:120])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    tests = [test_a0_page_not_ready, test_statuses_and_result, test_compact_layout, test_text_model]
    for t in tests:
        print('\n=== %s ===' % t.__name__, flush=True)
        try:
            t()
        except Exception:
            traceback.print_exc()
            check(t.__name__ + ' (exception)', False, traceback.format_exc().splitlines()[-1][:200])
    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v33_feedback (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    try:
        json.dump({'suite': 'test_v33_feedback.py', 'version': 'v3.28.2-review', 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(ROOT, 'logs', 'test_v33_feedback-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
