#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_v3273_geometry_engine.py — rc27.3 Codex P0: unified geometry clearance engine (HARD gate).

Covers: body overlap / edge contact / clearance; wire-through-body; wire-vs-pin; wire-vs-wire
(endpoint touch, overlap, legal same-net T, legal orthogonal X crossing = notice not error);
text-vs-wire / text-vs-body; keepout / page bounds; plancheck integration (GEOM_ codes);
gate integration (geometry_clearance_pass, lint_zero hard, text_bbox_overlap_zero hard).
"""
import copy
import json
import os
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
sys.path.insert(0, CANON)
from lib import geometry_engine as ge  # noqa: E402
from lib import plancheck, gate, textmodel  # noqa: E402

RESULTS = []


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''), flush=True)


def mk(bodies, pins=None, wires=None, labels=None, flags=None, nets=None, keepouts=None, pb=None):
    refs = list(bodies)
    return {'parts': [{'ref': r, 'x': 0, 'y': 0, 'rot': 0, 'block': 'B'} for r in refs],
            'blocks': [{'id': 'B', 'refs': refs, 'purpose': 'test'}],
            'bodies': bodies, 'pins': pins or {}, 'wires': wires or [], 'labels': labels or [], 'flags': flags or [],
            'targetNetlist': nets or {}, 'pinRot': {}, 'nc': [], 'batches': {'place': [], 'route': []},
            'keepouts': keepouts or [], 'pageBounds': pb or [-100, -100, 1000, 1000], 'meta': {}}


def codes(r):
    return [i['code'] for i in r['issues']]


def main():
    # ---------------------------------------------------------------- P0 geometry engine basics
    b = mk({'A': [0, 0, 20, 20], 'B': [10, 10, 30, 30]})
    r = ge.audit(b)
    check('G1. two bodies fully overlapping -> BODY_EDGE_COLLISION (hard)', (not r['ok']) and 'BODY_EDGE_COLLISION' in codes(r), codes(r))
    b = mk({'A': [0, 0, 20, 20], 'B': [20, 0, 40, 20]})
    r = ge.audit(b)
    check('G2. two bodies touching at an edge (gap == 0) -> BODY_EDGE_COLLISION (edge contact is a collision)', (not r['ok']) and 'BODY_EDGE_COLLISION' in codes(r), codes(r))
    b = mk({'A': [0, 0, 20, 20], 'B': [22, 0, 42, 20]})
    r = ge.audit(b)
    check('G3. two bodies 2 apart (< minBodyGap 5) -> BODY_CLEARANCE, not only overlap', (not r['ok']) and 'BODY_CLEARANCE' in codes(r), codes(r))
    b = mk({'A': [0, 0, 20, 20], 'B': [25, 0, 45, 20]})
    r = ge.audit(b)
    check('G4. two bodies 5 apart (= minBodyGap) -> PASS', r['ok'], codes(r))

    # wire through a non-own body
    pins = {'A': {'1': [-10, 10]}, 'B': {'1': [50, 10]}, 'X': {'1': [10, 50]}}
    bodies = {'A': [-30, 0, -10, 20], 'B': [50, 0, 70, 20], 'X': [0, 0, 20, 20]}
    w = {'net': 'N', 'pts': [-10, 10, 50, 10], 'batch': 'B'}
    p = mk(bodies, pins=pins, wires=[w], nets={'A.1': 'N', 'B.1': 'N', 'X.1': 'N2'})
    r = ge.audit(p)
    check('G5. wire runs through a part body (not its own pin) -> WIRE_BODY_COLLISION / WIRE_BODY_CLEARANCE',
          (not r['ok']) and any(c in codes(r) for c in ('WIRE_BODY_COLLISION', 'WIRE_BODY_CLEARANCE')), codes(r))

    # wire passing near an unrelated pin
    pins = {'A': {'1': [-10, 10], '2': [10, 9.5]}, 'B': {'1': [50, 10]}}
    bodies = {'A': [-30, 0, -10, 20], 'B': [50, 0, 70, 20]}
    p = mk(bodies, pins=pins, wires=[{'net': 'N', 'pts': [-10, 10, 50, 10]}], nets={'A.1': 'N', 'B.1': 'N', 'A.2': 'M'})
    r = ge.audit(p)
    check('G6. wire passes 0.5 unit from another pin (A.2, < clearance 1.0) -> WIRE_PIN_COLLISION', 'WIRE_PIN_COLLISION' in codes(r), codes(r))

    # different-net wires: endpoint touch on another wire
    pins = {'A': {'1': [-10, 10]}, 'B': {'1': [50, 10]}, 'C': {'1': [20, 40]}, 'D': {'1': [20, 10]}}
    bodies = {'A': [-30, 0, -10, 20], 'B': [50, 0, 70, 20], 'C': [10, 40, 30, 60], 'D': [10, 0, 30, 20]}
    wires = [{'net': 'N1', 'pts': [-10, 10, 50, 10]}, {'net': 'N2', 'pts': [20, 40, 20, 10]}]
    p = mk(bodies, pins=pins, wires=wires, nets={'A.1': 'N1', 'B.1': 'N1', 'C.1': 'N2', 'D.1': 'N2'})
    r = ge.audit(p)
    check('G7. different-net wire ENDPOINT touches another wire (T/endpoint) -> WIRE_WIRE_COLLISION', 'WIRE_WIRE_COLLISION' in codes(r), codes(r))

    # proper orthogonal X crossing (both strict interior) -> legal, notice only
    pins = {'A': {'1': [-10, 10]}, 'B': {'1': [70, 10]}, 'C': {'1': [30, -20]}, 'D': {'1': [30, 40]}}
    bodies = {'A': [-30, 0, -10, 20], 'B': [70, 0, 90, 20], 'C': [20, -40, 40, -20], 'D': [20, 40, 40, 60]}
    wires = [{'net': 'N1', 'pts': [-10, 10, 70, 10]}, {'net': 'N2', 'pts': [30, -20, 30, 40]}]
    p = mk(bodies, pins=pins, wires=wires, nets={'A.1': 'N1', 'B.1': 'N1', 'C.1': 'N2', 'D.1': 'N2'})
    r = ge.audit(p)
    check('G8. different-net wires cross as a clean orthogonal X (no junction dot) -> NOT an error; notice WIRE_CROSSING',
          r['ok'] and r['noticeCount'] == 1 and r['notices'][0]['code'] == 'WIRE_CROSSING', str(codes(r)) + ' notices=' + str(r['noticeCount']))

    # same-net T branch: legal connection, not a collision
    pins = {'A': {'1': [-10, 10]}, 'B': {'1': [70, 10]}, 'C': {'1': [30, 40]}}
    bodies = {'A': [-30, 0, -10, 20], 'B': [70, 0, 90, 20], 'C': [20, 40, 40, 60]}
    wires = [{'net': 'N1', 'pts': [-10, 10, 70, 10]}, {'net': 'N1', 'pts': [30, 40, 30, 10]}]
    p = mk(bodies, pins=pins, wires=wires, nets={'A.1': 'N1', 'B.1': 'N1', 'C.1': 'N1'})
    r = ge.audit(p)
    check('G9. same-net T branch (endpoint on same-net wire) is LEGAL — no WIRE_WIRE_COLLISION, plan ok', r['ok'] and 'WIRE_WIRE_COLLISION' not in codes(r), codes(r))

    # two different-net wires collinearly overlap / same segment
    wires = [{'net': 'N1', 'pts': [-10, 10, 70, 10]}, {'net': 'N2', 'pts': [10, 10, 50, 10]}]
    pins = {'A': {'1': [-10, 10]}, 'B': {'1': [70, 10]}}
    bodies = {'A': [-30, 0, -10, 20], 'B': [70, 0, 90, 20]}
    p = mk(bodies, pins=pins, wires=wires, nets={'A.1': 'N1', 'B.1': 'N1'})
    r = ge.audit(p)
    check('G10. two different-net wires overlapping along the same line -> WIRE_WIRE_COLLISION (hard)', 'WIRE_WIRE_COLLISION' in codes(r), codes(r))
    # too close parallel
    wires = [{'net': 'N1', 'pts': [-10, 10, 70, 10]}, {'net': 'N2', 'pts': [-10, 10.5, 70, 10.5]}]
    p = mk(bodies, pins=pins, wires=wires, nets={'A.1': 'N1', 'B.1': 'N1'})
    r = ge.audit(p)
    check('G11. two different-net wires 0.5 apart (< clearance 1.0) -> WIRE_WIRE_COLLISION', 'WIRE_WIRE_COLLISION' in codes(r), codes(r))

    # keepout + page bounds
    p = mk({'A': [-30, 0, -10, 20], 'B': [70, 0, 90, 20]}, pins={'A': {'1': [-10, 10]}, 'B': {'1': [70, 10]}},
           wires=[{'net': 'N1', 'pts': [-10, 10, 70, 10]}], nets={'A.1': 'N1', 'B.1': 'N1'},
           keepouts=[{'id': 'KB', 'rect': [20, 5, 30, 15]}], pb=[0, 0, 100, 100])
    r = ge.audit(p)
    check('G12. wire through a keepout -> WIRE_KEEPOUT_CLEARANCE (hard)', 'WIRE_KEEPOUT_CLEARANCE' in codes(r), codes(r))
    p = mk({'A': [-30, 0, -10, 20], 'B': [70, 0, 90, 20]}, pins={'A': {'1': [-10, 10]}, 'B': {'1': [70, 10]}},
           wires=[{'net': 'N1', 'pts': [-10, 10, 70, 10]}], nets={'A.1': 'N1', 'B.1': 'N1'}, pb=[0, 0, 60, 100])
    r = ge.audit(p)
    check('G13. wire extends beyond pageBounds -> WIRE_OUT_OF_BOUNDS', 'WIRE_OUT_OF_BOUNDS' in codes(r), codes(r))

    # text-box vs wire / body: use the f407 fixture + the old colliding wire (already fixed there), reproduce via mutation
    F = os.path.join(TESTS, 'fixtures', 'readback', 'f407')
    P = json.load(open(os.path.join(CANON, 'plans', 'f407.json'), encoding='utf-8'))
    RB = json.load(open(os.path.join(F, 'final_readback.json'), encoding='utf-8'))
    SH = {'final': os.path.join(F, 'shots', '05_final_export.png'), 'all': [os.path.join(F, 'shots', '05_final_export.png')]}
    p_bad = copy.deepcopy(P)
    # put wire12 back to y=390 (the old geometry that crossed the SWCK label text)
    p_bad['wires'][12]['pts'][3] = 390; p_bad['wires'][12]['pts'][5] = 390
    p_bad['meta']['planHash'] = plancheck.plan_hash(p_bad)
    r = ge.audit(p_bad)
    check('G14. wire overlaps a net-label TEXT box (old f407 wire12 y=390 case) -> TEXT_WIRE_CLEARANCE (hard)', 'TEXT_WIRE_CLEARANCE' in codes(r), codes(r)[:5])
    iss, _st = plancheck.validate_plan(p_bad)
    check('G15. plancheck.validate_plan integrates the geometry engine: old f407 text-wire collision now a GEOM_ blocking issue',
          any(i['code'] == 'GEOM_TEXT_WIRE_CLEARANCE' for i in iss), sorted(set(i['code'] for i in iss))[:6])
    # fixed fixture is clean
    iss_ok, st_ok = plancheck.validate_plan(P)
    check('G16. fixed f407 fixture: validate 0 issues; stats.geometryEngine issueCount==0; geometry engine ok',
          iss_ok == [] and ge.audit(P)['ok'], str(st_ok.get('geometryEngine'))[:120])

    # gate integration: geometry_clearance_pass present & true for the fixed fixture
    g = gate.evaluate(P, RB, True, dict(SH, final_size=os.path.getsize(SH['final']), final_nonblank=True))
    by = {c['name']: c for c in g['checks']}
    check('G17. gate has geometry_clearance_pass check and it is True for the fixed f407 readback', by.get('geometry_clearance_pass', {}).get('ok') is True, str(by.get('geometry_clearance_pass', {}).get('detail'))[:120])
    # gate: geometry hard -> plan with overlap fails
    p_over = copy.deepcopy(P); p_over['bodies']['R1'] = list(p_over['bodies']['C17']); p_over['meta']['planHash'] = plancheck.plan_hash(p_over)
    g2 = gate.evaluate(p_over, RB, True, dict(SH, final_size=os.path.getsize(SH['final']), final_nonblank=True))
    by2 = {c['name']: c for c in g2['checks']}
    check('G18. gate geometry_clearance_pass goes False when two bodies overlap -> drawing_gate_pass False',
          by2.get('geometry_clearance_pass', {}).get('ok') is False and g2.get('drawing_gate_pass') is False, g2.get('status'))
    # text is now hard: text lint-only fails lint_zero
    rb_t = copy.deepcopy(RB); rb_t['lint'] = {'total': 1, 'counts': {'LBL-LBL': 1}, 'findings': [{'rule': 'LBL-LBL', 'message': 'x'}]}
    g3 = gate.evaluate(P, rb_t, True, dict(SH, final_size=os.path.getsize(SH['final']), final_nonblank=True))
    by3 = {c['name']: c for c in g3['checks']}
    check('G19. rc27.3 text hard gate: text-collision lint fails lint_zero (old warning-only removed)',
          by3.get('lint_zero', {}).get('ok') is False and g3.get('drawing_gate_pass') is False, str(g3.get('status')))
    # text overlap (real texts) hard
    rb_o = copy.deepcopy(RB); rb_o['texts'] = [{'text': 'A', 'box': [0, 0, 10, 10], 'owner': 'part_attr'}, {'text': 'B', 'box': [5, 5, 15, 15], 'owner': 'part_attr'}]
    g4 = gate.evaluate(P, rb_o, True, dict(SH, final_size=os.path.getsize(SH['final']), final_nonblank=True))
    by4 = {c['name']: c for c in g4['checks']}
    check('G20. rc27.3 text hard gate: real text_bbox overlap fails text_bbox_overlap_zero', by4.get('text_bbox_overlap_zero', {}).get('ok') is False, str(by4.get('text_bbox_overlap_zero', {}).get('detail'))[:120])

    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_v3273_geometry_engine (v3.28.2-review): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    try:
        json.dump({'suite': 'test_v3273_geometry_engine.py', 'version': 'v3.28.2-review',
                   'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(ROOT, 'logs', 'test_v3273_geometry_engine-result.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
