#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v318_attr_perf.py — v3.28.2-review: attr stage N+1 getAll() optimisation + timing."""
import json
import os
import re
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
sys.path.insert(0, CANON)
from lib import jsgen  # noqa: E402

RESULTS = []
PLAN = json.load(open(os.path.join(TESTS, 'fixtures', 'frame', 'boost-plan-rc16-corrected.json'), encoding='utf-8'))


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''), flush=True)


def main():
    js = jsgen.stage_attr(PLAN, ['J1', 'R1', 'R2', 'F1', 'D2', 'C1', 'C2', 'C3'])
    check('A1. ATTRREFS kept (FakeEda regex + determinism)', 'var ATTRREFS=' in js and '"J1"' in js)
    check('A2. page-wide sch_PrimitiveAttribute.getAll() used for read + verify (no unguarded per-part getAll(c.id) loop)',
          js.count('sch_PrimitiveAttribute.getAll()') >= 2 and 'ga[ref]' in js and 'ga7[r2]' in js)
    # per-part getAll only as fallback when the page-wide grouping gave nothing for that ref
    parts = [m.start() for m in re.finditer(r'getAll\(c\.id\)', js)]
    check('A3. per-part getAll(c.id) exists only behind `if(!at6.length)` fallback', all('if(!at6.length)' in js[max(0, p - 220):p] for p in parts), 'n=%d' % len(parts))
    check('A4. save()/waitForAllDocsConsistent() only when changed>0 (no-op chunk skips save+wait; rc9 chunk0 was 148s with changed=0)',
          'if(changed>0){' in js and 'T.skippedSave=true' in js)
    check('A5. timing instrumentation returned: readAll/mod/save/wait/verify/fp/total', all(k in js for k in ('T.readAll=', 'T.mod=', 'T.save=', 'T.wait=', 'T.verify=', 'T.fp=', 'T.total=')))
    body = js.split('var ATTRREFS=', 1)[1]
    check('A6. attr stage body has no long sleeps (all <= 100ms)',
          all(int(m.group(1)) <= 100 for m in re.finditer(r'sleep\((\d+)\)', body)), str(re.findall(r'sleep\((\d+)\)', body)))
    # the old per-part pattern is gone from the main loop
    check('A7. old two-round per-ref getAll(c.id) loop (at6/at7 assigned unconditionally) removed',
          'var at6=(await eda.sch_PrimitiveAttribute.getAll(c.id))' not in js and 'var a7=(await eda.sch_PrimitiveAttribute.getAll(c2.id))' not in js)
    src = open(os.path.join(CANON, 'run_eda.py'), encoding='utf-8').read()
    check('A8. run_eda logs attr-timing when present; version 3.28.2-review', 'attr-timing' in src and '3.28.2-review' in src)
    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v318_attr_perf (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    try:
        json.dump({'suite': 'test_v318_attr_perf.py', 'version': 'v3.28.2-review', 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(ROOT, 'logs', 'test_v318_attr_perf-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
