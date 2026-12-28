#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v317_preview_keepout.py — v3.28.2-review: preview shows TITLE_BLOCK bottom-right + non-strict mismatch check."""
import json
import os
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
sys.path.insert(0, CANON)
from lib import plancheck, render_plan  # noqa: E402

RESULTS = []
FIX = os.path.join(TESTS, 'fixtures', 'frame')
PLAN = json.load(open(os.path.join(FIX, 'boost-plan-rc16-corrected.json'), encoding='utf-8'))


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''), flush=True)


def main():
    kp = PLAN['keepouts'][0]['rect']
    check('P1. corrected plan keepout is the y-up measured rect [459.8,0,1170,190.4] (bottom-right in API coords)',
          abs(kp[0] - 459.8) < 1 and abs(kp[1] - 0) < 1 and abs(kp[2] - 1170) < 1 and abs(kp[3] - 190.4) < 1, str(kp))
    out = os.path.join(TESTS, '_tmp_v317_preview.png')
    st = render_plan.render(PLAN, out, title='v317 test', view='page')
    try:
        from PIL import Image
        import numpy as np
        im = Image.open(out).convert('RGB'); W, H = im.size
        a = np.asarray(im).astype(int)
        red = (a[:, :, 0] > 150) & (a[:, :, 0] - a[:, :, 1] > 30) & (a[:, :, 0] - a[:, :, 2] > 30)
        # ignore the thin title text line at the top (first 40 px)
        red[:40, :] = False
        ys, xs = np.where(red)
        cy = float(ys.mean()) / H if len(ys) else -1
        top_red = int(red[:H // 2].sum())
        bot_red = int(red[H // 2:].sum())
        check('P2. preview PNG: the red keepout region is in the LOWER half (centroid y %.2f of image), bottom-right' % cy,
              len(ys) > 1000 and cy > 0.65 and bot_red > 10 * max(1, top_red), 'top_red=%d bot_red=%d' % (top_red, bot_red))
    except Exception as e:  # noqa: BLE001
        check('P2. preview PNG red-region check ran', False, 'exc: %s' % e)
    finally:
        try:
            os.remove(out)
        except Exception:
            pass
    # non-strict validate now catches keepout<->measurement mismatch (the rc16 plan bug)
    bad = json.loads(json.dumps(PLAN))
    bad['keepouts'][0]['rect'] = [459.8, 634.6, 1170, 825]   # old y-down keepout
    bad['meta']['planHash'] = plancheck.plan_hash(bad)
    iss, _ = plancheck.validate_plan(bad)     # NOT strict
    check('P3. default validate (non-strict) rejects an OLD y-down keepout that contradicts frameEvidence.measurement',
          any(i['code'] == 'FRAME_EVIDENCE_MEASUREMENT_MISMATCH' for i in iss), str(sorted(set(i['code'] for i in iss))[:5]))
    iss2, _ = plancheck.validate_plan(PLAN)
    check('P4. corrected plan validate (non-strict): 0 issues', iss2 == [], str(sorted(set(i['code'] for i in iss2))[:4]))
    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v317_preview_keepout (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    try:
        json.dump({'suite': 'test_v317_preview_keepout.py', 'version': 'v3.28.2-review', 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(ROOT, 'logs', 'test_v317_preview_keepout-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
