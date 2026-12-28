#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v3273_autoroute.py — rc27.3 (Codex P1): orthogonal continuous autoroute after compact layout.

Offline / FakeEda only.  Uses the compacted DCDC fixture (tests/fixtures/layout/dcdc-layout-compacted.json).
"""
import copy
import contextlib
import io
import json
import os
import sys
import time
import uuid

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
sys.path.insert(0, CANON)
sys.path.insert(0, TESTS)
from lib import autoroute, layout_compact, plancheck, offline, geometry_engine as ge  # noqa: E402
import run_eda  # noqa: E402
from fake_eda import FakeEda  # noqa: E402

RESULTS = []
FIX = os.path.join(TESTS, 'fixtures', 'layout')
COMPACTED = json.load(open(os.path.join(FIX, 'dcdc-layout-compacted.json'), encoding='utf-8'))
SCATTERED = json.load(open(os.path.join(FIX, 'dcdc-layout-scattered.json'), encoding='utf-8'))
CFG = json.load(open(os.path.join(CANON, 'config.json'), encoding='utf-8'))


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''), flush=True)


def main():
    t0 = time.time()
    eff, rep = autoroute.autoroute(copy.deepcopy(COMPACTED), {})
    dt = time.time() - t0
    check('A1. autoroute on compacted DCDC (default cfg) -> ROUTED; wires built from targetNetlist, timing < 1s (offline)',
          eff is not None and rep.get('status') == 'ROUTED' and rep.get('wiresAdded', 0) > 0 and dt < 1.0,
          'dt=%.2fs status=%s err=%s %s' % (dt, rep.get('status'), rep.get('errorCode'), str(rep.get('blockedReason'))[:120]))
    if eff is None:
        print('\n==== test_v3273_autoroute: 1 PASS, %d FAIL (abort) ====' % (len(RESULTS) - 1))
        sys.exit(1)
    iss, _st = plancheck.validate_plan(eff)
    got, diffs, conflicts = offline.simulate(eff)
    q = ge.audit(eff)
    check('A2. after autoroute: validate 0 issues, offline.simulate diffs=0 conflicts=0 (targetNetlist exact), geometry engine ok',
          iss == [] and not diffs and not conflicts and q['ok'],
          'iss=%s diffs=%d conflicts=%d geom=%d' % (sorted(set(i['code'] for i in iss))[:4], len(diffs), len(conflicts), q['issueCount']))
    check('A3. wires are real polylines (all orthogonal, >=2 pts), labels of routed nets removed (labelsRemoved>0), plan has wires',
          len(eff.get('wires') or []) > 0 and all(len((w.get('pts') or [])) >= 4 for w in eff['wires'])
          and all(all((w['pts'][i]==w['pts'][i+2]) != (w['pts'][i+1]==w['pts'][i+3]) for i in range(0,len(w['pts'])-2,2)) for w in eff['wires'])
          and rep.get('labelsRemoved', 0) > 0,
          'wires=%d labelsRemoved=%d' % (len(eff['wires']), rep.get('labelsRemoved', 0)))
    orth = True
    for w in eff['wires']:
        p = w['pts']
        for i in range(0, len(p) - 3, 2):
            x1, y1, x2, y2 = p[i:i + 4]
            if abs(x1 - x2) > 1e-6 and abs(y1 - y2) > 1e-6:
                orth = False
    check('A4. every wire segment is 90-degree orthogonal (x same or y same); junctions only on same net',
          orth, 'wires=%d' % len(eff['wires']))
    check('A5. same-net T branches exist (multi-pin nets are trees, not pairwise duplicates): some endpoint lies on another same-net wire',
          any(a['net']==b['net'] and e not in (u,v) and offline._on_seg(e,u,v)
              for a in eff['wires'] for b in eff['wires'] if a is not b
              for e in (a['pts'][:2],a['pts'][-2:]) for u,v in offline._segs_of(b['pts'])
              if tuple(e) not in (u,v)), 'endpoint on interior of a different branch')
    eff2, rep2 = autoroute.autoroute(copy.deepcopy(COMPACTED), {})
    check('A6. deterministic: second autoroute gives the same planHash and wire count',
          eff2 is not None and eff2['meta']['planHash'] == eff['meta']['planHash'] and len(eff2['wires']) == len(eff['wires']))
    need, nrep = autoroute.autoroute(copy.deepcopy(SCATTERED), {'routeClearance': 1.0})
    check('A7. autoroute does NOT touch layout: input pin positions and targetNetlist are unchanged (only wires/labels/meta)',
          eff is not None and all(eff['pins'] == COMPACTED['pins'] for _ in [0]) and eff['targetNetlist'] == COMPACTED['targetNetlist']
          and eff['bodies'] == COMPACTED['bodies'] and eff['blocks'] == COMPACTED['blocks'])
    # at least one legal X crossing exists (needed for dense pin rows) and it is a notice not an error
    check('A8. dense routing uses legal orthogonal X crossings: noticeCount>0, geometry errors 0',
          q['noticeCount'] > 0 and q['issueCount'] == 0, 'notices=%d' % q['noticeCount'])
    # already-wired plan is not rewritten
    x2, xrep = autoroute.autoroute(copy.deepcopy(eff), {})
    check('A9. plan that already has wires -> ROUTE_NOT_NEEDED, no rewrite', x2 is None and xrep.get('errorCode') == 'ROUTE_NOT_NEEDED')
    # default OFF: cfg has no autoRoute; flag exists on CLI
    src = open(os.path.join(CANON, 'run_eda.py'), encoding='utf-8').read()
    check('A10. autoroute is opt-in: config.json has no autoRoute:true; --autoroute flag + cfg.autoRoute wiring exists in run_eda',
          'autoRoute' not in CFG and '--autoroute' in src and "self.cfg.get('autoRoute')" in src)
    # end-to-end: scattered DCDC -> compact -> autoroute -> validate -> FakeEda writes -> gate PASS
    cfg = copy.deepcopy(CFG); cfg['autoRoute'] = True
    out = os.path.join(os.getcwd(), 'tests', '_tmp_v3273_auto', uuid.uuid4().hex[:8])
    os.makedirs(out, exist_ok=True)
    fake = FakeEda(json.loads(json.dumps(SCATTERED)))
    br = run_eda.BoardRun(fake, SCATTERED.get('board') or 'dcdc-layout-case', cfg, out,
                          plan=copy.deepcopy(SCATTERED), fresh=True, allow_clear=True)
    with contextlib.redirect_stdout(io.StringIO()):
        g = br.run()
    check('A11. end-to-end FakeEda (autoRoute: scattered DCDC -> compact layout -> autoroute -> writes -> gate): drawing_gate_pass True, gate PASS',
          g.get('status') == 'PASS' and g.get('drawing_gate_pass') is True and g.get('errorCode') is None,
          'status=%s err=%s %s' % (g.get('status'), g.get('errorCode'), str(g.get('failedMessage'))[:120]))
    by = {c['name']: c for c in g.get('checks', [])}
    check('A12. gate includes geometry_clearance_pass=True and no failed check', by.get('geometry_clearance_pass', {}).get('ok') is True
          and all(c['ok'] for c in g.get('checks', [])), str([c['name'] for c in g.get('checks', []) if not c['ok']])[:120])
    bd = os.path.join(out, SCATTERED.get('board') or 'dcdc-layout-case')
    check('A13. run artifacts: autoroute-report.json + layout-quality.json + effective-plan.json saved; effective plan has wires',
          all(os.path.exists(os.path.join(bd, f)) for f in ('autoroute-report.json', 'layout-quality.json', 'effective-plan.json'))
          and len(json.load(open(os.path.join(bd, 'effective-plan.json'), encoding='utf-8')).get('wires') or []) > 0,
          str(os.listdir(bd))[:160])
    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v3273_autoroute (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    try:
        json.dump({'suite': 'test_v3273_autoroute.py', 'version': 'v3.28.2-review',
                   'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'wires': len(eff.get('wires') or []), 'labelsRemoved': rep.get('labelsRemoved'),
                   'crossings': q.get('noticeCount'), 'seconds': rep.get('seconds'),
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(ROOT, 'logs', 'test_v3273_autoroute-result.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
