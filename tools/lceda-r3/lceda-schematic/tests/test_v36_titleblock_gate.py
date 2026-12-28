#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v36_titleblock_gate.py — v3.28.2-review: make title-block overlap fail BEFORE any real EDA write.

User feedback: a real run placed BT1/C2 inside the title block; the model had used a generic A4 fixture
keepout (not this page's measured title block) so validate never saw it.

v3.6:
  * frame_tool.inspect auto-measures the title block from the page PNG export (red outline pixel measurement
    -> official sheetBBox map) -> evidenceLevel REAL_PAGE_PNG_MEASUREMENT, pageBounds + TITLE_BLOCK keepout.
  * plancheck.validate_plan(strict_frame=True): frames must be MEASURED on THIS page; TEST_FIXTURE or missing
    measurement => FRAME_EVIDENCE_TEST_FIXTURE / FRAME_EVIDENCE_NOT_MEASURED / _MEASUREMENT_MISSING / _MISMATCH.
  * run_eda real-EDA pre-write gate: strict validate before the first invoke; failure -> FRAME_NOT_VERIFIED, 0 writes.
  * plan_tool.py validate --strict-frame ; plan_tool.py frame apply-evidence --plan --evidence
OFFLINE + FakeEda MOCK ONLY.
"""
import copy
import json
import os
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
if CANON not in sys.path:
    sys.path.insert(0, CANON)
if TESTS not in sys.path:
    sys.path.insert(0, TESTS)

import run_eda                                                    # noqa: E402
from fake_eda import FakeEda                                      # noqa: E402
from lib import plancheck                                         # noqa: E402
import frame_tool                                                 # noqa: E402

RESULTS = []
CFG = json.load(open(os.path.join(CANON, 'config.json'), encoding='utf-8'))
# LEGACY_CHECKMODE: these tests assert the per-atom/block-DRC behaviour -> pin the legacy check mode
CFG['batchLimits']['checkMode'] = 'atom'
CFG['batchLimits']['blockAtoms'] = False  # LEGACY_BLOCKATOMS: legacy per-device atom assertions
EXAMPLE = json.load(open(os.path.join(CANON, 'plan.example.json'), encoding='utf-8'))
FIX = os.path.join(TESTS, 'fixtures', 'frame')
PLAN = json.load(open(os.path.join(FIX, 'boost-plan-measured-A4.json'), encoding='utf-8'))
EV = json.load(open(os.path.join(FIX, 'frame-evidence-measured-A4.json'), encoding='utf-8'))
PNG = os.path.join(FIX, 'page-A4-1170x825-boost.png')


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:220] if detail else ''), flush=True)
    return bool(cond)


def codes(plan, strict=True):
    iss, st = plancheck.validate_plan(plan, strict_frame=strict)
    return iss, sorted(set(i['code'] for i in iss))


def main():
    # ---- 1. measurement from the real page PNG
    meas = frame_tool.measure_from_png(PNG)
    lg = frame_tool.measure_to_logical(meas, [0, 0, 1170, 825]) if meas.get('ok') else {}
    check('V1. measure_from_png detects outer frame + title-block outline in the real page export',
          meas.get('ok') is True and meas['exportPixelSize'] == [2200, 1421] and meas['outerFramePixel']['x'] == [17, 1973], str(meas.get('reason', '')))
    tb = lg.get('titleBlockRectLogical'); pb = lg.get('pageBounds')
    check('V2. measure_to_logical maps to the measured title block [459.8,0,1170,190.4] (API y-up; PNG y flipped) and pageBounds [20,20,1150,805]',
          tb and abs(tb[0] - 459.8) < 1 and abs(tb[1] - 0.0) < 1 and abs(tb[2] - 1170.0) < 1 and abs(tb[3] - 190.4) < 1
          and pb == [20.0, 20.0, 1150.0, 805.0], str(tb))
    check('V3. the measured title block is NOT the generic fixture one (fixture was [1243,1008,1643,1158] on a 1655x1170 page)',
          tb[0] < 500 and tb[1] < 5 and tb[2] <= 1170 and tb[3] < 250)

    # ---- 2. strict frame gate
    iss, cs = codes(EXAMPLE, strict=True)
    check('V4. TEST_FIXTURE frame (example plan) -> strict validate FAILS: FRAME_EVIDENCE_TEST_FIXTURE (+ measurement missing)',
          'FRAME_EVIDENCE_TEST_FIXTURE' in cs and 'FRAME_EVIDENCE_MEASUREMENT_MISSING' in cs, str(cs))
    iss_e, cs_e = codes(EXAMPLE, strict=False)
    check('V5. non-strict validate still accepts the example (offline/mock examples keep working)', iss_e == [] and cs_e == [])
    iss_p, cs_p = codes(PLAN, strict=True)
    check('V6. measured plan (boost attempt-2: REAL_PAGE_PNG_MEASUREMENT + measurement fields) passes strict validate: 0 issues',
          iss_p == [], str(cs_p[:6]))
    p = copy.deepcopy(PLAN); p['frameEvidence']['evidenceLevel'] = 'TEST_FIXTURE'
    _, cs = codes(p)
    check('V7. evidenceLevel TEST_FIXTURE -> FRAME_EVIDENCE_TEST_FIXTURE', 'FRAME_EVIDENCE_TEST_FIXTURE' in cs, str(cs))
    p = copy.deepcopy(PLAN); p['frameEvidence'].pop('measurement', None)
    _, cs = codes(p)
    check('V8. evidence without measurement fields -> FRAME_EVIDENCE_MEASUREMENT_MISSING', 'FRAME_EVIDENCE_MEASUREMENT_MISSING' in cs, str(cs))
    p = copy.deepcopy(PLAN); p['pageBounds'] = [20, 20, 1150, 700]
    _, cs = codes(p)
    check('V9. pageBounds edited by hand (differs from measured) -> FRAME_EVIDENCE_MEASUREMENT_MISMATCH', 'FRAME_EVIDENCE_MEASUREMENT_MISMATCH' in cs, str(cs))
    p = copy.deepcopy(PLAN); p['keepouts'][0]['rect'] = [450, 620, 1150, 805]
    _, cs = codes(p)
    check('V10. TITLE_BLOCK keepout moved/shrunk by hand -> FRAME_EVIDENCE_MEASUREMENT_MISMATCH', 'FRAME_EVIDENCE_MEASUREMENT_MISMATCH' in cs, str(cs))
    p = copy.deepcopy(PLAN); p['keepouts'] = [k for k in p['keepouts'] if k.get('id') != 'TITLE_BLOCK']
    _, cs = codes(p)
    check('V11. removing TITLE_BLOCK keepout -> FRAME_EVIDENCE_MEASUREMENT_MISMATCH (cannot drop the title block)', 'FRAME_EVIDENCE_MEASUREMENT_MISMATCH' in cs, str(cs))

    # ---- 3. the BT1/C2 symptom: item inside the measured title block -> BODY_KEEPOUT / TEXT_KEEPOUT etc.
    p = copy.deepcopy(PLAN)
    for q in p['parts']:
        if q['ref'] == 'C7':
            q['y'] = 80
    p['pins']['C7'] = {k: [v[0], v[1] - 300] for k, v in PLAN['pins']['C7'].items()}
    p['bodies']['C7'] = [PLAN['bodies']['C7'][0], PLAN['bodies']['C7'][1] - 300, PLAN['bodies']['C7'][2], PLAN['bodies']['C7'][3] - 300]
    p['meta']['planHash'] = plancheck.plan_hash(p)
    iss, cs = codes(p, strict=False)
    check('V12. a part moved into the measured title block -> BODY_KEEPOUT (+ label text keepout) BEFORE any EDA write (the BT1/C2 failure mode)',
          'BODY_KEEPOUT' in cs and 'TEXT_KEEPOUT' in cs, str(cs[:8]))

    # ---- 4. real-EDA pre-write gate: unmeasured frame -> FRAME_NOT_VERIFIED with ZERO invokes
    class RealLikeFake(FakeEda):
        is_fake = False
    fake = RealLikeFake(EXAMPLE)
    br = run_eda.BoardRun(fake, 'minimal-atomic', CFG, os.path.join(TESTS, '_tmp_v36_gate'), plan=EXAMPLE, fresh=True, allow_clear=True)
    import io
    import contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        g = br.run()
    check('V13. real-EDA (non-mock) run with TEST_FIXTURE frame -> FRAME_NOT_VERIFIED before first invoke: calls=0, writes=0, no clear',
          g.get('errorCode') == 'FRAME_NOT_VERIFIED' and fake.calls == [] and br.counters['writeInvokes'] == 0, 'err=%s calls=%s' % (g.get('errorCode'), fake.calls[:3]))
    # measured plan would pass the gate: use a RealLikeFake with the boost plan (limited: just check that the strict validate path returns 0 issues)
    iss_ok, _ = plancheck.validate_plan(PLAN, strict_frame=True)
    check('V14. the measured boost plan passes the same strict gate that real EDA uses (0 issues)', iss_ok == [], str(len(iss_ok)))

    # ---- 5. CLI: apply-evidence stamps measurement + hash and strict validate passes
    import subprocess
    tmp = os.path.join(TESTS, '_tmp_v36_cli')
    os.makedirs(tmp, exist_ok=True)
    p = copy.deepcopy(PLAN)
    for k in ('pageBounds', 'keepouts', 'frameVerified', 'frameEvidence'):
        p.pop(k, None)
    p['meta']['planHash'] = plancheck.plan_hash(p)
    pp = os.path.join(tmp, 'noframe.json')
    json.dump(p, open(pp, 'w', encoding='utf-8'), ensure_ascii=False)
    r = subprocess.run([sys.executable, '-X', 'utf8', 'plan_tool.py', 'frame', 'apply-evidence', '--plan', pp, '--evidence', os.path.join(FIX, 'frame-evidence-measured-A4.json'), '--out', os.path.join(tmp, 'stamped.json')], cwd=CANON, capture_output=True, text=True, timeout=120)
    stamped = json.load(open(os.path.join(tmp, 'stamped.json'), encoding='utf-8')) if os.path.exists(os.path.join(tmp, 'stamped.json')) else {}
    iss_s, _ = plancheck.validate_plan(stamped, strict_frame=True) if stamped else ([1], {})
    check('V15. CLI `plan_tool.py frame apply-evidence` stamps the measured frame (pageBounds+keepout+evidence) and strict validate passes; hash recomputed',
          r.returncode == 0 and stamped.get('frameEvidence', {}).get('evidenceLevel') == 'REAL_PAGE_PNG_MEASUREMENT'
          and stamped.get('meta', {}).get('planHash') == plancheck.plan_hash(stamped) and iss_s == [],
          (r.stdout or r.stderr or '')[-200:])
    r2 = subprocess.run([sys.executable, '-X', 'utf8', 'plan_tool.py', 'validate', '--plan', os.path.join(CANON, 'plan.example.json'), '--strict-frame'], cwd=CANON, capture_output=True, text=True, timeout=120)
    check('V16. CLI validate --strict-frame on example (fixture) -> exit 1 with FRAME_EVIDENCE_TEST_FIXTURE',
          r2.returncode == 1 and 'FRAME_EVIDENCE_TEST_FIXTURE' in (r2.stdout or '') + (r2.stderr or ''), str(r2.returncode))
    check('V17. EXECUTOR_VERSION is 3.28.2-review (semantics changed: strict frame gate)', run_eda.EXECUTOR_VERSION == '3.28.2-review')

    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v36_titleblock_gate (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    try:
        json.dump({'suite': 'test_v36_titleblock_gate.py', 'version': 'v3.28.2-review', 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(ROOT, 'logs', 'test_v36_titleblock_gate-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
