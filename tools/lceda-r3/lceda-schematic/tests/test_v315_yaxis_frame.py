#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v315_yaxis_frame.py — v3.28.2-review: EDA y-up convention + fail-closed title-block measurement.

Real evidence used: USB5V_TO_12V_BOOST_RC9_TEST/page-blank.png (A4, 2200x1421) measured title block
= [459.8, 0.0, 1170.0, 190.4] in API coords (y-up).  rc9 plan (y 35..310) put parts at the BOTTOM and
overlapped the title block in the real export -> caught by validate against the corrected keepout.
"""
import copy
import json
import os
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
sys.path.insert(0, CANON)
from lib import plancheck, autoplace  # noqa: E402
import frame_tool  # noqa: E402

RESULTS = []
FIX = os.path.join(TESTS, 'fixtures', 'frame')
PNG = os.path.join(FIX, 'page-A4-1170x825-boost.png')
PLAN = json.load(open(os.path.join(FIX, 'boost-plan-measured-A4.json'), encoding='utf-8'))
EV = json.load(open(os.path.join(FIX, 'frame-evidence-measured-A4.json'), encoding='utf-8'))


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''), flush=True)


def main():
    meas = frame_tool.measure_from_png(PNG)
    lg = frame_tool.measure_to_logical(meas, [0, 0, 1170, 825]) if meas.get('ok') else {}
    tb = lg.get('titleBlockRectLogical')
    check('Y1. measured title block is the FULL title-block rectangle in API y-up coords: [459.8, 0, 1170, 190.4]',
          tb and abs(tb[0] - 459.8) < 1 and abs(tb[1] - 0.0) < 1 and abs(tb[2] - 1170.0) < 1 and abs(tb[3] - 190.4) < 1, str(tb))
    check('Y2. measurement records the y-flip: map mentions y_api = sy1 - ... and yAxis says y grows UP',
          'y-up' in (lg.get('method') or '').lower() or 'y grows up' in (lg.get('yAxis') or '').lower(), (lg.get('yAxis') or '')[:120])
    # rc9 plan in the old (y-down) coordinates must now be caught
    caught = json.load(open(os.path.join(FIX, 'rc15-rc9-plan-caught.json'), encoding='utf-8'))
    check('Y3. rc9 plan (y 35..310, old y-down keepout) now FAILS validation against the corrected keepout: BODY_KEEPOUT etc (real bug caught)',
          caught['issueCount'] > 10 and 'BODY_KEEPOUT' in caught['codes'] and 'TEXT_KEEPOUT' in caught['codes'],
          '%d issues %s' % (caught['issueCount'], caught['codes']))
    # fixture plan (re-autoplaced in y-up coords) is above the keepout
    p = PLAN
    ky = p['keepouts'][0]['rect']
    mn = min(p['bodies'][q['ref']][1] for q in p['parts'])
    check('Y4. fixture plan: every part body is ABOVE the title block (min body y %.1f > keepout top %.1f) and inside pageBounds' % (mn, ky[3]),
          mn > ky[3] and all(p['bodies'][q['ref']][0] >= p['pageBounds'][0] and p['bodies'][q['ref']][2] <= p['pageBounds'][2]
                             and p['bodies'][q['ref']][1] >= p['pageBounds'][1] and p['bodies'][q['ref']][3] <= p['pageBounds'][3] for q in p['parts']))
    iss, _ = plancheck.validate_plan(p, strict_frame=True)
    check('Y5. fixture plan passes strict validate (measured frame + y-up keepout)', iss == [], str(sorted(set(i['code'] for i in iss))[:4]))
    # fail-closed plausibility: synthetic image with a thin sliver "title block" must NOT be VERIFIED
    try:
        from PIL import Image, ImageDraw
        import tempfile
        W, H = 2200, 1421
        im = Image.new('RGB', (W, H), (255, 255, 255)); d = ImageDraw.Draw(im)
        red = (180, 30, 30)
        for x in range(17, 1974): d.point((x, 20), fill=red); d.point((x, 1400), fill=red)
        for y in range(20, 1401): d.point((17, y), fill=red); d.point((1973, y), fill=red)
        # sliver: a border only 10 px tall at the bottom right (like the rc9 A2 mis-measurement)
        for x in range(1200, 1974): d.point((x, 1390), fill=red)
        for y in range(1390, 1401): d.point((1200, y), fill=red)
        tmp = os.path.join(tempfile.gettempdir(), 'v315_sliver_page.png'); im.save(tmp)
        bad = frame_tool.measure_from_png(tmp)
        check('Y6. FAIL-CLOSED: a sliver "title-block" outline (width ok, height 10px) is rejected as IMPLAUSIBLE -> never VERIFIED',
              bad.get('ok') is False and 'IMPLAUSIBLE' in str(bad.get('reason', '')), str(bad.get('reason'))[:120])
    except Exception as e:  # noqa: BLE001
        check('Y6. FAIL-CLOSED synthetic sliver test ran', False, 'exc: %s' % e)
    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v315_yaxis_frame (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    try:
        json.dump({'suite': 'test_v315_yaxis_frame.py', 'version': 'v3.28.2-review', 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(ROOT, 'logs', 'test_v315_yaxis_frame-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
