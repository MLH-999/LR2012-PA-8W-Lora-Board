#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v32_frame_speed.py — v3.28.2-review combined suite: frame/title-block hard gate + fit/preview
+ label-stage speedup + single-fresh/one-repair policy.  OFFLINE + FakeEda MOCK ONLY (no real EDA).

Run:  python tests/test_v32_frame_speed.py   (from package root or anywhere)
"""
import copy
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
if CANON not in sys.path:
    sys.path.insert(0, CANON)
if TESTS not in sys.path:
    sys.path.insert(0, TESTS)

import run_eda                                                # noqa: E402
from fake_eda import FakeEda                                  # noqa: E402
from lib import plancheck, frame, fit, atomic, jsgen, gate, render_plan, localcheck  # noqa: E402

PY = sys.executable
RESULTS = []
CFG = json.load(open(os.path.join(CANON, 'config.json'), encoding='utf-8'))
# LEGACY_CHECKMODE: these tests assert the per-atom/block-DRC behaviour -> pin the legacy check mode
CFG['batchLimits']['checkMode'] = 'atom'
CFG['batchLimits']['blockAtoms'] = False  # LEGACY_BLOCKATOMS: legacy per-device atom assertions
EXAMPLE = json.load(open(os.path.join(CANON, 'plan.example.json'), encoding='utf-8'))
F407 = json.load(open(os.path.join(CANON, 'plans', 'f407.json'), encoding='utf-8'))
FIXTURE = json.load(open(os.path.join(CANON, 'fixtures', 'frame', 'frame-A4-test.json'), encoding='utf-8'))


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
    iss, _ = plancheck.validate_plan(plan)
    return iss, sorted(set(i['code'] for i in iss))


def run_mock(plan, board, outroot, fresh=True, allow_clear=True, fake=None, **kw):
    fake = fake or FakeEda(plan, **kw)
    br = run_eda.BoardRun(fake, board, CFG, outroot, plan=plan, fresh=fresh, allow_clear=allow_clear)
    buf = io.StringIO()
    with contextlib_redirect(buf):
        g = br.run()
    return br, g, fake, buf.getvalue()


class contextlib_redirect:
    def __init__(self, buf):
        self.buf = buf

    def __enter__(self):
        import contextlib
        self._cm = contextlib.redirect_stdout(self.buf)
        return self._cm.__enter__()

    def __exit__(self, *a):
        return self._cm.__exit__(*a)


def translate_plan(plan, dx, dy):
    p = copy.deepcopy(plan)
    for q in p['parts']:
        q['x'] += dx; q['y'] += dy
    for ref, pm in p['pins'].items():
        for pn in pm:
            pm[pn] = [pm[pn][0] + dx, pm[pn][1] + dy]
    for ref, r in p['bodies'].items():
        p['bodies'][ref] = [r[0] + dx, r[1] + dy, r[2] + dx, r[3] + dy]
    for w in p['wires']:
        w['pts'] = [v + (dx if i % 2 == 0 else dy) for i, v in enumerate(w['pts'])]
    for f in p['flags']:
        f['x'] += dx; f['y'] += dy
    p['meta']['planHash'] = plancheck.plan_hash(p)
    return p


# ============================================================================ A. contract negatives
def test_frame_contract_negatives():
    base = EXAMPLE
    _, c0 = codes(base)
    check('A1. baseline example validates with the mandatory frame contract (0 issues)', c0 == [], str(c0))

    p = mut(base, lambda x: x.pop('pageBounds', None))
    iss, cs = codes(p)
    check('A2. missing pageBounds -> PAGE_BOUNDS_MISSING (not optional any more)', 'PAGE_BOUNDS_MISSING' in cs and any(i['path'] == 'pageBounds' for i in iss), str(cs))
    p = mut(base, lambda x: x.__setitem__('pageBounds', [12, 12, 1643]))
    _, cs = codes(p)
    check('A3. malformed pageBounds (3 numbers) -> PAGE_BOUNDS_MISSING', 'PAGE_BOUNDS_MISSING' in cs, str(cs))
    p = mut(base, lambda x: x.__setitem__('frameVerified', False))
    iss, cs = codes(p)
    check('A4. frameVerified=false -> FRAME_NOT_VERIFIED', 'FRAME_NOT_VERIFIED' in cs and any(i['path'] == 'frameVerified' for i in iss), str(cs))
    p = mut(base, lambda x: x.pop('frameVerified', None))
    _, cs = codes(p)
    check('A5. frameVerified missing -> FRAME_NOT_VERIFIED', 'FRAME_NOT_VERIFIED' in cs, str(cs))
    p = mut(base, lambda x: x.pop('frameEvidence', None))
    _, cs = codes(p)
    check('A6. frameEvidence missing -> FRAME_EVIDENCE_MISSING (data must be bound to project/page UUID)', 'FRAME_EVIDENCE_MISSING' in cs, str(cs))
    p = mut(base, lambda x: x['frameEvidence'].__setitem__('pageUuid', 'some-other-page'))
    _, cs = codes(p)
    check('A7. frameEvidence.pageUuid != plan.pageUuid -> FRAME_EVIDENCE_MISMATCH (no A4 template reuse)', 'FRAME_EVIDENCE_MISMATCH' in cs, str(cs))
    p = mut(base, lambda x: x['frameEvidence'].__setitem__('projectUuid', 'other-project'))
    _, cs = codes(p)
    check('A8. frameEvidence.projectUuid mismatch -> FRAME_EVIDENCE_MISMATCH', 'FRAME_EVIDENCE_MISMATCH' in cs, str(cs))
    p = mut(base, lambda x: x.pop('keepouts', None))
    _, cs = codes(p)
    check('A9. keepouts missing -> KEEPOUTS_INVALID', 'KEEPOUTS_INVALID' in cs, str(cs))
    p = mut(base, lambda x: x.__setitem__('keepouts', [{'id': 'TITLE_BLOCK', 'rect': [1, 2, 3], 'reason': 'x'}]))
    _, cs = codes(p)
    check('A10. keepout with malformed rect -> KEEPOUTS_INVALID', 'KEEPOUTS_INVALID' in cs, str(cs))
    p = mut(base, lambda x: (x.__setitem__('keepouts', []), x['frameEvidence'].__setitem__('extraKeepoutsChecked', False)))
    _, cs = codes(p)
    check('A11. empty keepouts without extraKeepoutsChecked=true -> KEEPOUTS_UNVERIFIED', 'KEEPOUTS_UNVERIFIED' in cs, str(cs))
    p = mut(base, lambda x: (x.__setitem__('keepouts', []), x['frameEvidence'].__setitem__('extraKeepoutsChecked', True)))
    _, cs = codes(p)
    check('A12. empty keepouts WITH frameEvidence.extraKeepoutsChecked=true -> allowed', 'KEEPOUTS_UNVERIFIED' not in cs and 'KEEPOUTS_INVALID' not in cs, str(cs))


# ============================================================================ B. real-geometry negatives
def test_frame_geometry_negatives():
    base = EXAMPLE
    # ---- body out of bounds while the part CENTRE stays inside pageBounds
    p = mut(base, lambda x: x['bodies'].__setitem__('R1', [1610, 200, 1655, 240]))
    iss, cs = codes(p)
    r1 = [q for q in p['parts'] if q['ref'] == 'R1'][0]
    inside_center = 12 <= r1['x'] <= 1643 and 12 <= r1['y'] <= 1158
    check('B1. part centre inside but BODY extends past pageBounds -> BODY_OUT_OF_BOUNDS', 'BODY_OUT_OF_BOUNDS' in cs and inside_center, 'centre=%s,%s codes=%s' % (r1['x'], r1['y'], cs))
    check('B2. BODY_OUT_OF_BOUNDS issue points at bodies.R1', any(i['code'] == 'BODY_OUT_OF_BOUNDS' and i['path'] == 'bodies.R1' for i in iss), str([(i['code'], i['path']) for i in iss[:4]]))
    # ---- body over the title block keepout (inside pageBounds)
    p = mut(base, lambda x: x['bodies'].__setitem__('R1', [1300, 1020, 1350, 1060]))
    iss, cs = codes(p)
    check('B3. body inside pageBounds but overlapping TITLE_BLOCK -> BODY_KEEPOUT (no body-move whitewash)', 'BODY_KEEPOUT' in cs and 'BODY_OUT_OF_BOUNDS' not in cs, str(cs))
    # ---- pin bar (anchor + pinRot) hits a keepout while the pin anchor itself is outside the keepout
    def pin_keepout(x):
        x['pins']['R1']['1'] = [1225, 1020]
    p = mut(base, pin_keepout)
    iss, cs = codes(p)
    anchor_outside = not (1243 <= 1225 <= 1643 and 1008 <= 1020 <= 1158)
    check('B4. pin anchor outside the keepout but the pin bar (pinRot=180) enters it -> PIN_KEEPOUT', 'PIN_KEEPOUT' in cs and anchor_outside, str(cs))
    # ---- pin out of bounds though its anchor is inside
    p = mut(base, lambda x: x['pins']['R1'].__setitem__('1', [1630, 200]))
    _, cs = codes(p)
    check('B5. pin anchor inside pageBounds but pin bar extends beyond -> PIN_OUT_OF_BOUNDS', 'PIN_OUT_OF_BOUNDS' in cs, str(cs))
    # ---- wire crossing keepout
    def add_wire(x):
        wi = len(x['wires'])
        x['wires'].append({'net': None, 'pts': [1250, 1050, 1300, 1050], 'batch': 'POWER'})
        x['batches']['route'][0]['wires'].append(wi)
    p = mut(base, add_wire)
    _, cs = codes(p)
    check('B6. wire inside/through title block -> WIRE_KEEPOUT', 'WIRE_KEEPOUT' in cs, str(cs))
    # ---- label auto lead (30 long) crossing keepout; pin anchor outside, pinRot=0 -> lead goes +x into keepout
    def label_into_keepout(x):
        x['pins']['R1']['1'] = [1225, 1020]
        x['pinRot']['R1.1'] = 0
    p = mut(base, label_into_keepout)
    _, cs = codes(p)
    check('B7. label auto lead (addNetLabel 30-long) crossing title block -> LABEL_KEEPOUT', 'LABEL_KEEPOUT' in cs, str(cs))
    check('B8. ... and the same fixture has no PIN_KEEPOUT (pin bar points away; lead is what hits)', 'PIN_KEEPOUT' not in cs, str(cs))
    # ---- GND flag box crossing keepout
    def add_flag(x):
        fi = len(x['flags'])
        x['flags'].append({'x': 1250, 'y': 1000, 'batch': 'POWER'})
        x['batches']['route'][0]['flags'].append(fi)
    p = mut(base, add_flag)
    _, cs = codes(p)
    check('B9. GND flag symbol box ([x-10,y]-[x+10,y+19]) over title block -> FLAG_KEEPOUT', 'FLAG_KEEPOUT' in cs, str(cs))
    check('B10. all frame codes are the documented set (no typo / silent rename)',
          set(frame.FRAME_CODES) >= {'PAGE_BOUNDS_MISSING', 'FRAME_NOT_VERIFIED', 'BODY_OUT_OF_BOUNDS', 'BODY_KEEPOUT', 'PIN_OUT_OF_BOUNDS', 'PIN_KEEPOUT',
                                     'WIRE_KEEPOUT', 'LABEL_KEEPOUT', 'FLAG_KEEPOUT'})


# ============================================================================ C. fit-layout + preview
def test_fit_layout():
    bad = translate_plan(EXAMPLE, 1500, 0)
    iss, cs = codes(bad)
    check('C1. +1500 shift makes real geometry leave pageBounds (BODY/... + _OUT_OF_BOUNDS)', 'BODY_OUT_OF_BOUNDS' in cs, str(cs))
    fitted, rep = fit.fit_plan(bad)
    check('C2. fit-layout returns FITTED with a rigid translation only', fitted is not None and rep['status'] == 'FITTED', str(rep.get('blockedReason')))
    check('C3. minimal shift for the right-edge overflow: dx=-117, dy=0 (pageBounds x1=1643, max geometry x=1760)', rep['shift']['dx'] == -117.0 and rep['shift']['dy'] == 0.0, str(rep['shift']))
    iss2, cs2 = codes(fitted)
    check('C4. fitted plan re-validates clean (0 issues) and its hash is recomputed to match', iss2 == [] and rep['planHashRecomputed'] is True and fitted['meta']['planHash'] == plancheck.plan_hash(fitted), str(cs2[:5]))
    check('C5. fitted plan leaves targetNetlist / nc / pinRot / batches / blocks untouched',
          fitted['targetNetlist'] == bad['targetNetlist'] and fitted['nc'] == bad['nc'] and fitted['pinRot'] == bad['pinRot'] and fitted['batches'] == bad['batches'] and fitted['blocks'] == bad['blocks'])
    ok_move = True
    for qb, qf in zip(bad['parts'], fitted['parts']):
        if abs((qf['x'] - qb['x']) - (-117.0)) > 1e-6 or abs((qf['y'] - qb['y']) - 0.0) > 1e-6 or qf['rot'] != qb['rot']:
            ok_move = False
    for ref in bad['pins']:
        for pn in bad['pins'][ref]:
            if abs((fitted['pins'][ref][pn][0] - bad['pins'][ref][pn][0]) + 117.0) > 1e-6 or abs(fitted['pins'][ref][pn][1] - bad['pins'][ref][pn][1]) > 1e-6:
                ok_move = False
    for ref in bad['bodies']:
        if any(abs((fitted['bodies'][ref][i] - bad['bodies'][ref][i]) - (-117.0 if i % 2 == 0 else 0.0)) > 1e-6 for i in range(4)):
            ok_move = False
    for wb, wf in zip(bad['wires'], fitted['wires']):
        if any(abs((wf['pts'][i] - wb['pts'][i]) - (-117.0 if i % 2 == 0 else 0.0)) > 1e-6 for i in range(len(wb['pts']))):
            ok_move = False
    for fb, ff in zip(bad['flags'], fitted['flags']):
        if abs((ff['x'] - fb['x']) + 117.0) > 1e-6 or abs(ff['y'] - fb['y']) > 1e-6:
            ok_move = False
    check('C6. parts / pins / bodies / wires / flags all translated by the same (dx,dy); rotations unchanged', ok_move)
    check('C7. relative positions preserved (pairwise deltas) & netlist unchanged', rep['relativePositionsPreserved'] is True and rep['netlistUnchanged'] is True)
    f2, rep2 = fit.fit_plan(fitted)
    check('C8. fit-layout is idempotent: fitting a fitted plan gives shift (0,0) and the same planHash', rep2['shift']['dx'] == 0.0 and rep2['shift']['dy'] == 0.0 and f2['meta']['planHash'] == fitted['meta']['planHash'], str(rep2['shift']))
    # ---- keepout-overlap plan -> fit moves it out of the title block
    bad2 = translate_plan(EXAMPLE, 1200, 850)
    _, cs_bad2 = codes(bad2)
    f3, rep3 = fit.fit_plan(bad2)
    check('C9. plan whose bodies hit TITLE_BLOCK is fitted away from the keepout (KEEPOUT codes present before)', ('BODY_KEEPOUT' in cs_bad2) and f3 is not None and rep3['status'] == 'FITTED', str(cs_bad2[:6]))
    _, cs3 = codes(f3) if f3 is not None else (None, ['NO_FIT'])
    check('C10. ... and the fitted plan has no *_KEEPOUT / *_OUT_OF_BOUNDS issues and targetNetlist unchanged', cs3 == [] and f3['targetNetlist'] == bad2['targetNetlist'], str(cs3[:5]))
    # ---- impossible: content wider than the safe area -> BLOCKED (no scaling / no deletion)
    imp = mut(EXAMPLE, lambda x: (x['bodies'].__setitem__('J1', [0, 90, 80, 130]), x['bodies'].__setitem__('R1', [1580, 190, 1665, 230])))
    reg = fit.feasible_region(imp)
    f4, rep4 = fit.fit_plan(imp)
    check('C11. un-fittable content (span 1665 > pageBounds width 1631) -> fit-layout BLOCKED, no plan produced', reg == [] and f4 is None and rep4['status'] == 'BLOCKED', str(rep4.get('blockedReason'))[:120])
    check('C12. BLOCKED report says why (NO_FEASIBLE_TRANSLATION), no scaling / no deletion', 'NO_FEASIBLE_TRANSLATION' in str(rep4.get('blockedReason')) and {p['ref'] for p in imp['parts']} == {p['ref'] for p in EXAMPLE['parts']})


def test_fit_cli_and_render():
    tmp = tempfile.mkdtemp(prefix='v32_fit_')
    try:
        bad = translate_plan(EXAMPLE, 1500, 0)
        bp = os.path.join(tmp, 'bad.json'); save(bp, bad)
        fp = os.path.join(tmp, 'fitted.json'); rp = os.path.join(tmp, 'fit-report.json')
        rc, out = sub(['plan_tool.py', 'fit-layout', '--plan', bp, '--out', fp, '--report', rp])
        check('C13. CLI `plan_tool.py fit-layout --plan bad.json --out fitted.json --report ...` -> exit 0, files written', rc == 0 and os.path.isfile(fp) and os.path.isfile(rp), out.strip().splitlines()[-1] if out.strip() else '')
        fitted = load(fp); rep = load(rp)
        rc2, out2 = sub(['plan_tool.py', 'validate', '--plan', fp])
        check('C14. CLI validate on the fitted plan -> VALID 0 issues', rc2 == 0 and 'VALID: 0 issues' in out2 and rep['ok'] is True, out2.strip().splitlines()[-1] if out2.strip() else '')
        # impossible plan via CLI -> exit 2, out not written
        imp = mut(EXAMPLE, lambda x: (x['bodies'].__setitem__('J1', [0, 90, 80, 130]), x['bodies'].__setitem__('R1', [1580, 190, 1665, 230])))
        ip = os.path.join(tmp, 'impossible.json'); save(ip, imp); outp = os.path.join(tmp, 'should-not-exist.json')
        rc3, out3 = sub(['plan_tool.py', 'fit-layout', '--plan', ip, '--out', outp])
        check('C15. CLI fit-layout on un-fittable plan -> exit 2 BLOCKED, no output plan written', rc3 == 2 and 'BLOCKED' in out3 and not os.path.exists(outp), out3.strip().splitlines()[-1] if out3.strip() else '')
        # preview PNG + SVG: bad plan shows collisions; fitted plan is clean
        png_bad = os.path.join(tmp, 'bad-preview.png'); svg_bad = os.path.join(tmp, 'bad-preview.svg')
        rc4, out4 = sub(['plan_tool.py', 'render', '--plan', bp, '--out', png_bad, '--svg', svg_bad])
        st_bad = json.loads(out4[out4.index('{'):out4.rindex('}') + 1]) if '{' in out4 else {}
        check('C16. CLI render on the bad plan -> PNG+SVG written, frameIssues>0 with highlighted collisions', rc4 == 0 and os.path.isfile(png_bad) and os.path.isfile(svg_bad)
              and st_bad.get('frameIssues', 0) > 0 and any(st_bad.get('highlight', {}).values()), out4.strip().splitlines()[-1][:120] if out4.strip() else '')
        png_ok = os.path.join(tmp, 'fitted-preview.png'); svg_ok = os.path.join(tmp, 'fitted-preview.svg')
        rc5, out5 = sub(['plan_tool.py', 'render', '--plan', fp, '--out', png_ok, '--svg', svg_ok])
        st_ok = json.loads(out5[out5.index('{'):out5.rindex('}') + 1]) if '{' in out5 else {}
        from PIL import Image
        im = Image.open(png_ok); w, h = im.size
        check('C17. CLI render on the fitted plan -> frameIssues=0, PNG nonblank (>=1200 px wide) + SVG', rc5 == 0 and st_ok.get('frameIssues') == 0 and w >= 1200 and h > 300 and os.path.getsize(png_ok) > 20000, 'size=%sx%s' % (w, h))
        svgtxt = open(svg_ok, encoding='utf-8').read()
        check('C18. preview shows pageBounds, KEEPOUT, designators, pins, wires, label leads, GND flag, collision caption',
              'pageBounds' in svgtxt and 'KEEPOUT TITLE_BLOCK' in svgtxt and '<text' in svgtxt and '<polyline' in svgtxt and 'frame issues=' in svgtxt)
        # after fit: atoms are re-cut from the fitted plan, checkpoint carries the NEW planHash
        outroot = os.path.join(tmp, 'run')
        br, g, fake, log = run_mock(fitted, 'fitted', outroot)
        ck = load(os.path.join(outroot, 'fitted', 'checkpoint.json'))
        check('C19. after fit-layout the run uses the fitted plan: checkpoint planHash == fitted hash (not the bad plan hash)',
              ck['planHash'] == fitted['meta']['planHash'] and ck['planHash'] != bad['meta']['planHash'] and g.get('drawing_gate_pass') is True,
              'fit=%s bad=%s' % (fitted['meta']['planHash'][:12], bad['meta']['planHash'][:12]))
        check('C20. stage ids are re-derived from the fitted plan (same deterministic task split as running fitted fresh)',
              [s['id'] for s in run_eda.build_stages(fitted)] == [k for k in ck['order'] if k in [s['id'] for s in run_eda.build_stages(fitted)]])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================================ D. frame inspect / evidence (offline derivation)
def test_frame_inspect_offline_derive():
    tmp = tempfile.mkdtemp(prefix='v32_frame_')
    try:
        raw = {'at': '2026-12-18T15:00:00', 'project': {'uuid': 'p-uuid', 'name': 'demo'},
               'page': {'uuid': 'pg-uuid', 'name': 'P1', 'parentSchematicUuid': 's-uuid', 'showTitleBlock': True},
               'sheets': [{'primitiveId': '9004173b39b2ff11'}], 'sheetCount': 1,
               'sheetBBox': {'minX': 0, 'minY': 0, 'maxX': 1655, 'maxY': 1170},
               'titleBlockData': {'Size': 'A4', 'Width': 1655, 'Height': 1170, 'Border': '1', 'Blade Width': 10, 'Title Block Position': '3', 'Title Block': '1'},
               'rectCount': 0, 'symbolGeometry': None}
        rp = os.path.join(tmp, 'raw-probe.json'); save(rp, raw)
        rc, out = sub(['frame_tool.py', 'derive', '--from-snapshot', rp, '--out', os.path.join(tmp, 'ev.json')])
        ev = load(os.path.join(tmp, 'ev.json'))
        check('D1. frame inspect/derive without a title-block rectangle -> FRAME_GEOMETRY_UNVERIFIED, blocked, exit 3 (never guess from A4)', rc == 3 and ev['status'] == 'FRAME_GEOMETRY_UNVERIFIED' and ev['blocked'] is True and ev.get('code') == 'FRAME_GEOMETRY_UNVERIFIED' and ev.get('planFieldsProduced') is None, str(ev.get('reason')))
        check('D2. ... the evidence records id + sheet bbox + titleBlockData config + attempts (no invented pageBounds)', ev['identity']['pageUuid'] == 'pg-uuid' and ev['observed']['sheetBBox']['maxX'] == 1655 and len(ev.get('attempts', [])) >= 3 and 'pageBounds' not in json.dumps(ev.get('planFieldsProduced')))
        raw2 = dict(raw); raw2['titleBlockRect'] = [1243, 1008, 1643, 1158]; raw2['pageBounds'] = [12, 12, 1643, 1158]
        raw2['keepouts'] = [{'id': 'TITLE_BLOCK', 'rect': raw2['titleBlockRect'], 'reason': 'x'}]
        raw2['extraKeepoutsChecked'] = True
        rp2 = os.path.join(tmp, 'raw-probe-verified.json'); save(rp2, raw2)
        rc2, out2 = sub(['frame_tool.py', 'derive', '--from-snapshot', rp2, '--out', os.path.join(tmp, 'ev2.json')])
        ev2 = load(os.path.join(tmp, 'ev2.json'))
        check('D3. when the raw evidence DOES contain the title-block rectangle + safe area -> FRAME_GEOMETRY_VERIFIED with plan fields (future-proof path)',
              rc2 == 0 and ev2['status'] == 'FRAME_GEOMETRY_VERIFIED' and ev2['planFieldsProduced']['frameVerified'] is True and ev2['planFieldsProduced']['frameEvidence']['pageUuid'] == 'pg-uuid', str(ev2.get('status')))
        check('D4. TEST fixture is explicitly marked TEST_FIXTURE / verifiedOnRealPage=false (not a claim about the real page)', FIXTURE['evidenceLevel'] == 'TEST_FIXTURE' and FIXTURE['provenance']['verifiedOnRealPage'] is False and 'TEST_FIXTURE' in FIXTURE['keepouts'][0]['reason'])
        # apply-fixture CLI on a frame-stripped plan
        p = mut(EXAMPLE, lambda x: [x.pop(k, None) for k in ('pageBounds', 'keepouts', 'frameVerified', 'frameEvidence')])
        pp = os.path.join(tmp, 'noframe.json'); save(pp, p)
        rc3, out3 = sub(['plan_tool.py', 'validate', '--plan', pp])
        check('D5. frame-stripped plan is INVALID (PAGE_BOUNDS_MISSING etc.)', rc3 == 1 and 'PAGE_BOUNDS_MISSING' in out3 and 'FRAME_NOT_VERIFIED' in out3, out3.strip().splitlines()[-1] if out3.strip() else '')
        out4 = os.path.join(tmp, 'stamped.json')
        rc4, out4s = sub(['plan_tool.py', 'frame', 'apply-fixture', '--plan', pp, '--fixture', os.path.join(CANON, 'fixtures', 'frame', 'frame-A4-test.json'), '--out', out4])
        rc5, out5 = sub(['plan_tool.py', 'validate', '--plan', out4])
        check('D6. `plan_tool.py frame apply-fixture` stamps the documented TEST fixture: validate -> VALID 0 issues, hash recomputed', rc4 == 0 and rc5 == 0 and 'VALID: 0 issues' in out5 and load(out4)['meta']['planHash'] == plancheck.plan_hash(load(out4)), out5.strip().splitlines()[-1] if out5.strip() else '')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================================ E. executor hard gate: invalid plan -> ZERO EDA writes
def test_invalid_plan_zero_writes():
    tmp = tempfile.mkdtemp(prefix='v32_zero_')
    try:
        cases = []
        cases.append(('missing pageBounds', mut(EXAMPLE, lambda x: x.pop('pageBounds', None))))
        cases.append(('frameVerified=false', mut(EXAMPLE, lambda x: x.__setitem__('frameVerified', False))))
        cases.append(('body out of bounds', mut(EXAMPLE, lambda x: x['bodies'].__setitem__('R1', [1610, 200, 1655, 240]))))
        cases.append(('body over title block', mut(EXAMPLE, lambda x: x['bodies'].__setitem__('R1', [1300, 1020, 1350, 1060]))))
        cases.append(('label lead over title block', mut(EXAMPLE, lambda x: (x['pins']['R1'].__setitem__('1', [1225, 1020]), x['pinRot'].__setitem__('R1.1', 0)))))
        cases.append(('flag over title block', mut(EXAMPLE, lambda x: (x['flags'].append({'x': 1250, 'y': 1000, 'batch': 'POWER'}), x['batches']['route'][0]['flags'].append(len(x['flags']) - 1)))))
        for nm, pl in cases:
            outroot = os.path.join(tmp, re.sub(r'\W+', '_', nm))
            fake = FakeEda(pl)
            br, g, fake, log = run_mock(pl, 'zero', outroot, fake=fake)
            ok = g.get('errorCode') == 'PLAN_INVALID' and fake.calls == [] and br.counters['writeInvokes'] == 0 and br.counters['invokes'] == 0
            check('E. illegal plan [%s] -> PLAN_INVALID before the first EDA invoke: calls=0, writes=0, gate FAIL' % nm, ok, 'err=%s calls=%s' % (g.get('errorCode'), fake.calls[:3]))
        # CLI: invalid plan -> exit 1, no out dir created (fails before EDA)
        bp = os.path.join(tmp, 'bad.json'); save(bp, cases[2][1])
        outdir = os.path.join(tmp, 'cli_out_should_not_exist')
        rc, out = sub(['run_eda.py', '--plan', bp, '--out', outdir])
        check('E7. CLI run_eda.py with an invalid plan -> exit 1 PLAN_INVALID, out dir NOT created (no EDA contact)', rc == 1 and 'PLAN_INVALID' in out and not os.path.isdir(outdir), out.strip().splitlines()[-1][:120] if out.strip() else '')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================================ F. speed: snapshot reuse / conditional reads / merged labels / screenshots
def test_speed_static():
    pre = jsgen.prelude(EXAMPLE)
    check('F1. openPage fail-fast precheck (v3.3 A0): explicit project/page+readyState; at most ONE reopen (no 14/12 loops); PAGE_NOT_READY; fast when ready', 'openPagePrecheck' in pre and 'PAGE_NOT_READY' in pre and 'i<14' not in pre and 'i<12' not in pre and 'reopenAttempts=1' in pre and 'getDocumentReadyState' in pre and 'await openPagePrecheck()' in jsgen.stage_open(EXAMPLE))
    check('F2. readLabels(ws) accepts already-read wires (no second readWires)', 'async function readLabels(ws){ ws = ws || await readWires();' in pre)
    check('F3. stateFp(st, ws, l) accepts already-read parts/wires/labels', 'async function stateFp(st, ws, l){' in pre and '_st = st || await readParts()' in pre and '_ws = ws || await readWires()' in pre and '_l = l || await readLabels(_ws)' in pre)
    route_power = [rb for rb in EXAMPLE['batches']['route'] if rb['name'] == 'POWER'][0]
    atoms = atomic.build_block_atoms(EXAMPLE, route_power)
    # find a label-only chunk and a wire/flag-only chunk from the real atom items
    lab_chunk = None; wire_chunk = None
    for a in atoms:
        for s in a['sides']:
            if s['items'] and all(it['t'] == 'l' for it in s['items']):
                lab_chunk = (a, s['items'])
            if s['items'] and any(it['t'] == 'w' for it in s['items']) and not any(it['t'] == 'l' for it in s['items']):
                wire_chunk = (a, s['items'])
    assert lab_chunk and wire_chunk, 'example must have a label-only chunk and a wire-containing chunk'
    body_lab = jsgen.stage_atom_write(EXAMPLE, 'POWER', lab_chunk[1]).split('await openPage();', 1)[1]
    body_wire = jsgen.stage_atom_write(EXAMPLE, 'POWER', wire_chunk[1]).split('await openPage();', 1)[1]
    body_flag = jsgen.stage_atom_write(EXAMPLE, 'POWER', [{'t': 'f', 'i': 0}]).split('await openPage();', 1)[1]
    check('F4. label-only chunk: reads wires ONCE for readLabels(curWires) (not twice)', body_lab.count('await readWires(') == 1 and 'await readLabels(curWires)' in body_lab, 'readWires=%d' % body_lab.count('await readWires('))
    check('F5. wire/flag chunk with NO label: does not call readLabels at all', 'await readLabels(' not in body_wire and 'await readWires(' in body_wire)
    check('F6. flag-only chunk: reads no wires and no labels (HAS_W/HAS_L false)', 'await readWires(' not in body_flag and 'await readLabels(' not in body_flag and 'HAS_W=false' in jsgen.stage_atom_write(EXAMPLE, 'POWER', [{'t': 'f', 'i': 0}]))
    check('F7. atom write computes fp from the local updated snapshot (stateFp(stLocal, curWires, labs)); no stateFp() re-read', 'stateFp(stLocal, curWires, labs)' in body_lab and 'await stateFp()' not in body_lab)
    chk_js = jsgen.stage_atom_check(EXAMPLE, ['C1.1'], 'POWER', {'key': 'k', 'label': 'l', 'kind': 'device2'}, expect_fp='fp-x')
    chk_body = chk_js.split('await openPage();', 1)[1]
    check('F8. atom check: ONE readback (stateFp(st,ws,labs)), compares EXPECTFP, returns fpChanged; NO routine screenshot (png:null, no shot())', 'stateFp(st, ws, labs)' in chk_body and 'EXPECTFP=' in chk_js and 'fpChanged' in chk_body and 'png:null' in chk_body and 'await shot(' not in chk_body and 'await stateFp()' not in chk_body)
    check('F9. block completion screenshot is kept; failure diagnostic screenshot generator exists', 'var png = await shot();' in jsgen.stage_block_drc(EXAMPLE, 'POWER', ['C1.1']).split('await openPage();', 1)[1] and 'var png = await shot();' in jsgen.stage_diag_shot(EXAMPLE).split('await openPage();', 1)[1])
    # merged label-only atoms keep <= atomItems labels per batch (f407)
    merged = [a for a in atomic.build_atomic_tasks(F407) if a.get('kind') == 'label-batch']
    check('F10. label-only atoms of one block are merged (f407: SWD 3->1 = 5 labels; PWR_IN 2->1 = 2 labels; cap 8)',
          len(merged) == 2 and sorted(sum(len(s['items']) for s in a['sides']) for a in merged) == [2, 5] and all(sum(len(s['items']) for s in a['sides']) <= 8 for a in merged))
    check('F11. two-pin DEVICE atoms keep side1 -> side2 (never merged into a label batch)', all(a['kind'] != 'label-batch' or all(it['t'] == 'l' for s in a['sides'] for it in s['items']) for a in atomic.build_atomic_tasks(F407)))


def test_speed_runtime_f407():
    tmp = tempfile.mkdtemp(prefix='v32_f407_')
    try:
        t0 = time.time()
        fake = FakeEda(F407)
        br, g, fake, log = run_mock(F407, 'f407', tmp, fake=fake)
        wall = time.time() - t0
        perf = load(os.path.join(tmp, 'f407', 'perf.json'))
        c = perf['counters']
        inv = perf['screenshots']
        check('G1. f407 mock run: gate PASS, 37 atoms (40 - 3 merged label-only), 11 block DRC + final = 12 full DRC (unchanged count)',
              g.get('status') == 'PASS' and c['atomicTaskCount'] == 37 and c['fullDrcCalls'] == 12 and c['atomicTaskDone'] == 37, str(c.get('atomicTaskCount')))
        check('G2. no routine atom screenshots: atomRoutine=0; atom stages carry shot=null', inv['atomRoutine'] == 0 and all(rec.get('shot') in (None, '') for k, rec in load(os.path.join(tmp, 'f407', 'checkpoint.json'))['stages'].items() if k.startswith('03_atom_')))
        check('G3. block screenshots kept: 11 block png + place 11 + final 2 = 24 png', inv['block'] == 11 and inv['place'] == 11 and inv['final'] == 2 and inv['totalPng'] == 24, json.dumps(inv))
        check('G4. full DRC only at block completion + final (12 triggers; no atom triggers, no diag)', all(t.startswith('03_blockdrc_') or t == '05_final_read' for t in c['fullDrcTriggerStages']) and c['diagShots'] == 0, str(c['fullDrcTriggerStages'][:3]))
        merged = [a for a in atomic.build_atomic_tasks(F407) if a.get('kind') == 'label-batch']
        calls_ok = True; detail = ''
        for a in merged:
            cc = [x for x in fake.calls if x.startswith(a['stageId'])]
            detail += a['stageId'] + ':' + ','.join(cc) + ' '
            if len(cc) != 2 or not cc[0].endswith('/s0') or not cc[1].endswith('/chk'):
                calls_ok = False
        check('G5. each merged label batch is ONE write invoke (<=8 items) + ONE local check; no per-label open/check', calls_ok and len(merged) == 2, detail)
        check('G6. policy/perf fields recorded: singleFresh, maxRepairsPerBlock=1, mergeLabelAtoms=true, atomicRoutineShots=0, screenshots inventory', perf['policy']['singleFresh'] is True and perf['policy']['maxRepairsPerBlock'] == 1 and perf['policy']['mergeLabelAtoms'] is True and c.get('atomicRoutineShots') == 0 and 'screenshots' in perf)
        # ---- resume: idempotent skip, no duplicate writes, zero extra DRC
        n_before = (len(fake.parts), len(fake.wires), len(fake.labels), len(fake.flags))
        fake2 = FakeEda(F407); fake2.restore(fake.snapshot())
        br2, g2, fake2, log2 = run_mock(F407, 'f407', tmp, fresh=False, allow_clear=False, fake=fake2)
        n_after = (len(fake2.parts), len(fake2.wires), len(fake2.labels), len(fake2.flags))
        n_stages = len(run_eda.build_stages(F407, CFG['batchLimits']))
        check('G7. resume (same plan/state, non-fresh): only 00_open invoked, all stages skipped, 0 extra full DRC', fake2.calls == ['00_open'] and br2.counters['skippedStages'] == n_stages and br2.counters['fullDrcCalls'] == 0, 'calls=%s skipped=%d' % (fake2.calls[:3], br2.counters['skippedStages']))
        check('G8. resume adds nothing: parts/wires/labels/flags counts identical; gate still PASS', n_before == n_after and g2.get('status') == 'PASS', '%s -> %s' % (n_before, n_after))
        check('G9. resume block-DRC count does not increase (checkpoint gate/status reused; final gate evaluated once from readback only)', g2.get('status') == g.get('status') and br2.counters['fullDrcCalls'] == 0)
        # ---- EXECUTOR_VERSION
        ck = load(os.path.join(tmp, 'f407', 'checkpoint.json'))
        check('G10. EXECUTOR_VERSION bumped to 3.28.2-review and recorded in the new checkpoint', run_eda.EXECUTOR_VERSION == '3.28.2-review' and ck['executorVersion'] == '3.28.2-review')
        ck_old = copy.deepcopy(ck); ck_old['executorVersion'] = '3.1.0-rc2'
        tmp2 = tempfile.mkdtemp(prefix='v32_oldck_')
        try:
            os.makedirs(os.path.join(tmp2, 'f407'))
            save(os.path.join(tmp2, 'f407', 'checkpoint.json'), ck_old)
            fake3 = FakeEda(F407); fake3.restore(fake.snapshot())
            br3, g3, fake3, log3 = run_mock(F407, 'f407', tmp2, fresh=False, allow_clear=False, fake=fake3)
            check('G11. an old-version checkpoint is NOT reused: STATE_CONFLICT / epoch mismatch, zero EDA invokes (no silent old-checkpoint pass)', g3.get('errorCode') == 'STATE_CONFLICT' and fake3.calls == [] and 'epoch mismatch' in g3.get('failedMessage', ''), str(g3.get('errorCode')))
        finally:
            shutil.rmtree(tmp2, ignore_errors=True)
        # ---- no whitelist, module fingerprint pinned for rc28
        gt = open(os.path.join(CANON, 'lib', 'gate.py'), 'rb').read()
        check('G12. final gate module updated for RC28.2 design review and readback checks (sha256 eb76ea7a…) and no whitelist in it', hashlib.sha256(gt).hexdigest().startswith('eb76ea7aafdd247472883baff4b067c03e94607b962fdaeb2d53352ae07c1565') and 'whitelist' not in gt.decode('utf-8').lower())
        check('G13. final gate checks (from the mock run) include netlist_diff_zero / drc_zero / lint_zero / final_screenshot_*; all PASS (no whitelist)',
              all(c2['ok'] for c2 in g['checks']) and {'netlist_diff_zero', 'drc_zero', 'lint_zero'} <= {c2['name'] for c2 in g['checks']} and len(g['checks']) >= 15, str(len(g['checks'])))
        print('    [f407 mock wall %.2fs]' % wall)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================================ H. failure paths: repair-once, stale cache, merge failure location, diag shot
def test_repair_and_stale_cache():
    tmp = tempfile.mkdtemp(prefix='v32_repair_')
    try:
        fake = FakeEda(EXAMPLE, bad_atom_check='03_atom_POWER_01')
        br, g, fake, log = run_mock(EXAMPLE, 'minimal-atomic', tmp, fake=fake)
        calls = fake.calls
        check('H1. local check fails -> ONE local repair for that block (idempotent re-write + ONE re-check), then stop', g.get('errorCode') == 'ATOM_CHECK_FAILED' and br.counters['repairAttempts'] == 1 and br.counters['repairBlocks'] == ['POWER'] and any('/r0/s0' in c for c in calls) and any('/r0/chk' in c for c in calls), str(calls[-6:]))
        diag = load(os.path.join(tmp, 'minimal-atomic', 'diagnostic_03_atom_POWER_01.json'))
        shot = diag.get('shot')
        check('H2. failure diagnostics kept: diagnostic json (repairedOnce=true, problems, DRC trigger) + diagnostic PNG exists', diag.get('repairedOnce') is True and diag.get('problems') and os.path.isfile(shot) and os.path.getsize(shot) > 1000 and 'local-check failed after local repair' in diag['diagnostic']['trigger'], str(diag.get('diagnostic', {}).get('trigger')))
        check('H3. after the failed repair the run STOPS: nothing follows the diag calls, exactly ONE diagnostic full DRC (diag:…)', calls[-2:] == ['03_atom_POWER_01/shot', '03_atom_POWER_01/diag'] and br.counters['fullDrcCalls'] == 1 and br.counters['fullDrcTriggerStages'] == ['diag:03_atom_POWER_01'], str(br.counters['fullDrcTriggerStages']))
        check('H4. routine atom screenshot still absent; diagnostic shot taken by the dedicated /shot read (diagShots=1)', br._shot_inventory()['atomRoutine'] == 0 and br.counters['diagShots'] == 1 and any(c.endswith('/shot') for c in calls))
        # ---- POLICY: no second fresh on the same out dir / page / plan after a failed fresh
        fake2 = FakeEda(EXAMPLE)
        br2, g2, fake2, log2 = run_mock(EXAMPLE, 'minimal-atomic', tmp, fake=fake2)
        check('H5. POLICY single-fresh: re-running --fresh --allow-clear after a failed fresh -> POLICY_STOP, zero EDA invokes (no whole-page redraw / no PASS farming)', g2.get('errorCode') == 'POLICY_STOP' and fake2.calls == [] and br2.counters['writeInvokes'] == 0, 'err=%s calls=%s' % (g2.get('errorCode'), fake2.calls[:3]))
        pol = load(os.path.join(tmp, 'minimal-atomic', 'run_policy.json'))
        check('H6. policy history records the failed fresh attempt (outcome/planHash/pageUuid/errorCode)', len(pol['attempts']) >= 1 and pol['attempts'][-1]['outcome'] == 'FAILED' and pol['attempts'][-1]['planHash'] == plancheck.plan_hash(EXAMPLE))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # ---- external page change between write and check: fresh readback detects it; stale cache cannot pass
    tmp = tempfile.mkdtemp(prefix='v32_stale_')
    try:
        fake = FakeEda(EXAMPLE, change_after_write={'03_atom_POWER_01/s1': True})
        br, g, fake, log = run_mock(EXAMPLE, 'minimal-atomic', tmp, fake=fake)
        problems = []
        dpath = os.path.join(tmp, 'minimal-atomic', 'diagnostic_03_atom_POWER_01.json')
        if os.path.isfile(dpath):
            problems = load(dpath)['problems']
        check('H7. external page change after a write -> the next read is FRESH, fp differs from the write fp (fpChangedAtCheck>0), and the stale-state check FAILS (not a false pass)',
              g.get('errorCode') == 'ATOM_CHECK_FAILED' and fake.externalChanges == 1 and br.counters.get('fpChangedAtCheck', 0) >= 1 and bool(problems), 'err=%s fpChanged=%s' % (g.get('errorCode'), br.counters.get('fpChangedAtCheck')))
        check('H8. the mismatch is diagnosed on the atom (NETLIST_MISMATCH / CONNECTIVITY_SIM_MISMATCH / SHORT_CONFLICT), after ONE repair attempt it still fails and stops',
              any(p['code'] in ('NETLIST_MISMATCH', 'CONNECTIVITY_SIM_MISMATCH', 'SHORT_CONFLICT') for p in problems) and br.counters['repairAttempts'] == 1 and any('/r0/chk' in c for c in fake.calls), str(sorted(set(p['code'] for p in problems))))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_merged_label_failure_location():
    tmp = tempfile.mkdtemp(prefix='v32_mergefail_')
    try:
        merged = [a for a in atomic.build_atomic_tasks(F407) if a.get('kind') == 'label-batch']
        a = [x for x in merged if sum(len(s['items']) for s in x['sides']) == 5][0]
        items = [it for s in a['sides'] for it in s['items']]
        fake = FakeEda(F407, fail_labels={a['stageId'] + '/s0': 1})
        br, g, fake, log = run_mock(F407, 'f407', tmp, fake=fake)
        failed_item = items[0]['i']                       # FakeEda burns the injected failure on the 1st label write
        lb = F407['labels'][failed_item]
        rp = '%s.%s' % (lb['ref'], lb['pin'])
        msg = g.get('failedMessage', '') + ''
        check('H9. ONE label fails inside a merged batch -> ATOM_SIDE_FAILED, failure located to the exact item and ref.pin', g.get('errorCode') == 'ATOM_SIDE_FAILED' and ('l%d' % failed_item) in msg and ('"refPin": "%s"' % rp) in msg and rp in msg, msg[-220:])
        check('H10. the merged batch stops at the failed item (no later bisects): failed stage is the merged label batch %s, only s0 invoked' % a['stageId'],
              ('03_atom' in (g.get('failedStage') or '')) and g.get('failedStage') == a['stageId'] and [c for c in fake.calls if c.startswith(a['stageId'])] == [a['stageId'] + '/s0'], str([c for c in fake.calls if c.startswith(a['stageId'])]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================================ main
def main():
    tests = [test_frame_contract_negatives, test_frame_geometry_negatives, test_fit_layout, test_fit_cli_and_render,
             test_frame_inspect_offline_derive, test_invalid_plan_zero_writes, test_speed_static, test_speed_runtime_f407,
             test_repair_and_stale_cache, test_merged_label_failure_location]
    for t in tests:
        print('\n=== %s ===' % t.__name__, flush=True)
        try:
            t()
        except Exception:
            traceback.print_exc()
            check(t.__name__ + ' (exception)', False, traceback.format_exc().splitlines()[-1][:200])
    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v32_frame_speed (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    try:
        outdir = os.path.join(ROOT, 'logs')
        os.makedirs(outdir, exist_ok=True)
        json.dump({'suite': 'test_v32_frame_speed.py', 'version': 'v3.28.2-review', 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(outdir, 'test_v32_frame_speed-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
