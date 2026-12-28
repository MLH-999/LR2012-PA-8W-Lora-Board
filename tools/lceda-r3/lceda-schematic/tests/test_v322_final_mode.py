#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v322_final_mode.py — v3.28.2-review: default = NO per-atom check, DRC checked at the end; gap x1.2."""
import copy
import io
import contextlib
import json
import os
import sys
import tempfile

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
sys.path.insert(0, CANON)
sys.path.insert(0, TESTS)
import run_eda  # noqa: E402
from fake_eda import FakeEda  # noqa: E402

RESULTS = []
CFG = json.load(open(os.path.join(CANON, 'config.json'), encoding='utf-8'))
F407 = json.load(open(os.path.join(CANON, 'plans', 'f407.json'), encoding='utf-8'))
PLAN = json.load(open(os.path.join(TESTS, 'fixtures', 'frame', 'boost-plan-rc16-corrected.json'), encoding='utf-8'))


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:400]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:240] if detail else ''), flush=True)


def main():
    check('M1. default checkMode == final; gap default 36 (was 30, x1.2); margin 14.4 (was 12)',
          run_eda.DEFAULT_LIMITS.get('checkMode') == 'final' and CFG.get('batchLimits', {}).get('checkMode') == 'final'
          and run_eda.DEFAULT_LIMITS.get('atomItems') == 8)
    import inspect
    from lib import autoplace
    sig = inspect.signature(autoplace.autoplace)
    check('M1b. autoplace defaults gap=36 / margin=14.4', sig.parameters['gap'].default == 36.0 and sig.parameters['margin'].default == 14.4,
          'gap=%s margin=%s' % (sig.parameters['gap'].default, sig.parameters['margin'].default))
    st = run_eda.build_stages(PLAN, dict(run_eda.DEFAULT_LIMITS))
    kinds = [s['kind'] for s in st]
    check('M2. default stage list: NO block_drc stages, still atoms (blocks) + final read (DRC at final)',
          'block_drc' not in kinds and kinds.count('atom') == 6 and kinds.count('final') == 1, str(sorted(set(kinds))))

    out = tempfile.mkdtemp(prefix='v322_final_')
    fake = FakeEda(F407)
    br = run_eda.BoardRun(fake, 'f407', copy.deepcopy(CFG), out, plan=copy.deepcopy(F407), fresh=True, allow_clear=True)
    with contextlib.redirect_stdout(io.StringIO()):
        g = br.run()
    perf = json.load(open(os.path.join(out, 'f407', 'perf.json'), encoding='utf-8'))
    c = perf['counters']
    check('M3. f407 mock, default final mode: gate PASS (all checks), DRC only at final (fullDrcCalls == 1)',
          g.get('status') == 'PASS' and c.get('fullDrcCalls') == 1 and all(x['ok'] for x in g['checks']),
          'status=%s drc=%s fails=%s' % (g.get('status'), c.get('fullDrcCalls'), [x['name'] for x in g['checks'] if not x['ok']][:3]))
    check('M4. invokes 132 (legacy atom+block checks) -> 42 (default: blockAtoms + final-only DRC, no atom checks)',
          c.get('invokes') == 42 and c.get('atomicTaskCount') == 11, 'invokes=%s atoms=%s' % (c.get('invokes'), c.get('atomicTaskCount')))
    check('M5. no atom-check stage records (writes only); final readback still verifies netlist/DRC/lint (netlist_diff_zero, drc_zero, lint_zero present)',
          any(x['name'] == 'netlist_diff_zero' and x['ok'] for x in g['checks']) and any(x['name'] == 'drc_zero' and x['ok'] for x in g['checks'])
          and any(x['name'] == 'lint_zero' and x['ok'] for x in g['checks']))
    auth = [x for x in g['checks'] if x['name'] in ('labels_match_plan', 'nc_list_matches_plan', 'text_bbox_overlap_zero', 'wires_cover_plan')]
    check('M6. final gate checks unchanged/present (labels, nc, text, wires): %d' % len(auth), len(auth) == 4 and all(x['ok'] for x in auth), str([(x['name'], x['ok']) for x in auth]))
    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v322_final_mode (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    try:
        json.dump({'suite': 'test_v322_final_mode.py', 'version': 'v3.28.2-review', 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'f407_final_mode': {'invokes': c.get('invokes'), 'fullDrcCalls': c.get('fullDrcCalls'), 'atoms': c.get('atomicTaskCount')},
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(ROOT, 'logs', 'test_v322_final_mode-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
