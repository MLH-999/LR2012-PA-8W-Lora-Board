#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v321_attr_order.py — v3.28.2-review: attr normalisation BEFORE the first block DRC.

Why: rc5..rc20 order was place -> atoms -> block DRC -> attr.  Library values (long strings) were only
normalised AFTER block DRC, so the block DRC reported LBL-ATTR / ATTR-PIN collisions (long value text)
and the operator had to move parts afterwards.  Now the default order is:
place -> nc -> attr -> [atoms + block DRC] -> final.  If an attr stage ran before a block DRC, the
intermediate classifier is told attrs_done=True -> a leftover ATTRMATCHCODE is a real failure, not masked.
"""
import json
import os
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
sys.path.insert(0, CANON)
import run_eda  # noqa: E402
from lib import localcheck  # noqa: E402

RESULTS = []
PLAN = json.load(open(os.path.join(TESTS, 'fixtures', 'frame', 'boost-plan-rc16-corrected.json'), encoding='utf-8'))


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:400]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''), flush=True)


def main():
    lim = dict(run_eda.DEFAULT_LIMITS); lim['checkMode'] = 'block'  # keep block DRC stages to assert order
    check('C0. default attrBeforeBlockDrc is True', lim.get('attrBeforeBlockDrc') is True, str(lim.get('attrBeforeBlockDrc')))
    st = run_eda.build_stages(PLAN, lim)
    ids = [s['id'] for s in st]
    first_attr = min(i for i, s in enumerate(st) if s['kind'] == 'attr')
    last_attr = max(i for i, s in enumerate(st) if s['kind'] == 'attr')
    first_block = min(i for i, s in enumerate(st) if s['kind'] == 'block_drc')
    first_atom = min(i for i, s in enumerate(st) if s['kind'] == 'atom')
    check('C1. default order: attr stages come BEFORE the first atom and first block DRC',
          last_attr < first_atom < first_block, 'attr %d..%d, atom %d, block %d' % (first_attr, last_attr, first_atom, first_block))
    check('C2. nc stays right after place (before attr): %s' % ids[:10], ids.index('04_nc_00') < first_attr)
    stf = run_eda.build_stages(PLAN, dict(run_eda.DEFAULT_LIMITS))
    check('C1b. default checkMode=final: NO block DRC stages at all (only atoms + final; DRC at final read)', not any(x['kind'] == 'block_drc' for x in stf) and any(x['kind'] == 'final' for x in stf), 'kinds=%s' % sorted(set(x['kind'] for x in stf)))
    lim2 = dict(lim); lim2['attrBeforeBlockDrc'] = False
    st2 = run_eda.build_stages(PLAN, lim2)
    last_attr2 = max(i for i, s in enumerate(st2) if s['kind'] == 'attr')
    first_block2 = min(i for i, s in enumerate(st2) if s['kind'] == 'block_drc')
    check('C3. opt-out attrBeforeBlockDrc=false restores the legacy order (attr after block DRC)', last_attr2 > first_block2)
    # classifier: with attrs done, a leftover ATTRMATCHCODE must NOT be allowed
    probs, allowed = localcheck.classify_intermediate(PLAN, {'total': 1, 'items': [{'rule': 'ATTRMATCHCODE', 'prims': ['R1']}]}, {'total': 0, 'findings': []}, {'USB_IN'}, attrs_done=True)
    check('C4. with attrs_done=True a leftover ATTRMATCHCODE is a problem (not masked)',
          any(p['code'] == 'DRC_ATTRMATCHCODE_AFTER_ATTR' for p in probs), str([p['code'] for p in probs]))
    probs2, allowed2 = localcheck.classify_intermediate(PLAN, {'total': 1, 'items': [{'rule': 'ATTRMATCHCODE', 'prims': ['R1']}]}, {'total': 0, 'findings': []}, {'USB_IN'}, attrs_done=False)
    check('C5. with attrs_done=False (legacy order) ATTRMATCHCODE is still an allowed intermediate', probs2 == [] and allowed2['drc'].get('ATTRMATCHCODE') == 1)
    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v321_attr_order (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    try:
        json.dump({'suite': 'test_v321_attr_order.py', 'version': 'v3.28.2-review', 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(ROOT, 'logs', 'test_v321_attr_order-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
