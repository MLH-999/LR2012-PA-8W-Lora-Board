# -*- coding: utf-8 -*-
"""fit.py — minimal rigid translation to satisfy pageBounds + keepouts (v3.2, offline).

`fit_plan(plan)` computes the MINIMUM whole-plan translation (dx, dy) that puts every real geometry item
(bodies, pin bars, wires, label auto leads, GND flags) inside `pageBounds` and out of every keepout,
then applies it to all coordinates and recomputes `meta.planHash`.

  * no scaling, no part deletion, no threshold change;
  * relative positions, rotations, block membership, targetNetlist, nc, batches and pinRot are untouched;
  * if no translation can satisfy the constraints -> BLOCKED (caller writes nothing).

Feasible translations form an intersection of rectangles; we compute it exactly for rectangle items and
for the bounding box of segment items (conservative for diagonal wires: a wire is never allowed to have a
box overlapping a keepout).  The point of that region nearest (0,0) is the minimal Euclidean shift.
"""
import copy
import hashlib
import json
import math

from . import frame

EPS = 1e-9
SHRINK = 1e-6


def _rect_minus(base, f):
    """base minus the interior of f (touching f's boundary is allowed)."""
    ix0 = max(base[0], f[0] + SHRINK); ix1 = min(base[1], f[1] - SHRINK)
    iy0 = max(base[2], f[2] + SHRINK); iy1 = min(base[3], f[3] - SHRINK)
    if ix0 >= ix1 or iy0 >= iy1:
        return [base]
    out = []
    if base[0] < ix0:
        out.append([base[0], ix0, base[2], base[3]])
    if ix1 < base[1]:
        out.append([ix1, base[1], base[2], base[3]])
    if base[2] < iy0:
        out.append([ix0, ix1, base[2], iy0])
    if iy1 < base[3]:
        out.append([ix0, ix1, iy1, base[3]])
    return out


def _intersect(a, b):
    x0 = max(a[0], b[0]); x1 = min(a[1], b[1])
    y0 = max(a[2], b[2]); y1 = min(a[3], b[3])
    if x0 <= x1 + EPS and y0 <= y1 + EPS:
        return [x0, x1, y0, y1]
    return None


def feasible_region(plan, pb=None, keepouts=None):
    """List of translation rectangles [tx0,tx1,ty0,ty1] that satisfy every frame constraint; [] = impossible."""
    if pb is None or keepouts is None:
        pb2, ko2, _ = frame.get_contract(plan)
        pb = pb2 if pb is None else pb
        keepouts = ko2 if keepouts is None else keepouts
    if pb is None:
        return []
    region = [[-1e12, 1e12, -1e12, 1e12]]
    for it in _fit_items(plan):
        if it['shape'] == 'rect':
            r = it['rect']
            base = [pb[0] - r[0], pb[2] - r[2], pb[1] - r[1], pb[3] - r[3]]
            forb = [[k['rect'][0] - r[2], k['rect'][2] - r[0], k['rect'][1] - r[3], k['rect'][3] - r[1]] for k in keepouts]
        else:
            ax, ay = it['a']; bx, by = it['b']
            x0, x1 = min(ax, bx), max(ax, bx); y0, y1 = min(ay, by), max(ay, by)
            base = [pb[0] - x0, pb[2] - x1, pb[1] - y0, pb[3] - y1]
            forb = [[k['rect'][0] - x1, k['rect'][2] - x0, k['rect'][1] - y1, k['rect'][3] - y0] for k in keepouts]
        if base[0] > base[1] + EPS or base[2] > base[3] + EPS:
            return []
        allowed = [base]
        for f in forb:
            nxt = []
            for a in allowed:
                nxt.extend(_rect_minus(a, f))
            allowed = nxt
            if not allowed:
                break
        if not allowed:
            return []
        region = [r for a in region for b in allowed for r in [_intersect(a, b)] if r is not None]
        if not region:
            return []
    return region



def _fit_items(plan):
    """frame.collect + predicted NET-LABEL text boxes (v3.3: fit-layout must avoid text boxes too)."""
    from . import textmodel
    items = list(frame.collect(plan))
    for li, lab in enumerate(plan.get('labels') or []):
        if not isinstance(lab, dict):
            continue
        box, _info = textmodel.label_text_box(plan, lab)
        if box:
            items.append({'kind': 'TEXT', 'key': 'labeltext%d' % li, 'shape': 'rect', 'rect': box})
    return items


def _clamp(pt, r):
    return [min(max(pt[0], r[0]), r[1]), min(max(pt[1], r[2]), r[3])]


def _candidate_points(region):
    pts = []
    for r in region:
        pts.append(_clamp([0.0, 0.0], r))
        # a few interior points (in case the exact boundary is numerically rejected by the precise checker)
        w = max(0.0, r[1] - r[0]); h = max(0.0, r[3] - r[2])
        for fx in (0.0, 0.5):
            for fy in (0.0, 0.5):
                pts.append([r[0] + w * fx, r[2] + h * fy])
        pts.append([(r[0] + r[1]) / 2.0, (r[2] + r[3]) / 2.0])
    # unique + sort by |t| (Euclidean), then L1, then (dx, dy)
    seen = set(); out = []
    for p in pts:
        k = (round(p[0], 6), round(p[1], 6))
        if k in seen:
            continue
        seen.add(k)
        out.append([k[0], k[1]])
    out.sort(key=lambda p: (math.hypot(p[0], p[1]), abs(p[0]) + abs(p[1]), p[0], p[1]))
    return out


def apply_shift(plan, dx, dy, recompute_hash=True):
    """Return a deep copy with every coordinate translated by (dx,dy); hash recomputed."""
    p = copy.deepcopy(plan)
    for q in p.get('parts', []):
        q['x'] = round(q['x'] + dx, 6); q['y'] = round(q['y'] + dy, 6)
    for ref, pm in (p.get('pins') or {}).items():
        for pn, xy in pm.items():
            if isinstance(xy, list) and len(xy) == 2:
                pm[pn] = [round(xy[0] + dx, 6), round(xy[1] + dy, 6)]
    for ref, r in (p.get('bodies') or {}).items():
        if isinstance(r, list) and len(r) == 4:
            p['bodies'][ref] = [round(r[0] + dx, 6), round(r[1] + dy, 6), round(r[2] + dx, 6), round(r[3] + dy, 6)]
    for w in p.get('wires', []):
        pts = w.get('pts') or []
        w['pts'] = [round(v + (dx if i % 2 == 0 else dy), 6) for i, v in enumerate(pts)]
    for f in p.get('flags', []):
        f['x'] = round(f['x'] + dx, 6); f['y'] = round(f['y'] + dy, 6)
    if recompute_hash:
        from . import plancheck
        p.setdefault('meta', {})['planHash'] = plancheck.plan_hash(p)
    return p


def _electrical_fingerprint(plan, shift=(0.0, 0.0)):
    """Content that must NOT change because of a rigid shift (coords are removed / made relative)."""
    def h(o):
        return hashlib.sha256(json.dumps(o, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()

    parts = [{'ref': q.get('ref'), 'lcsc': q.get('lcsc'), 'value': q.get('value'), 'rot': q.get('rot'), 'block': q.get('block')}
             for q in plan.get('parts', [])]
    wires = [{'net': w.get('net'), 'pts': [round(v - (shift[0] if i % 2 == 0 else shift[1]), 6) for i, v in enumerate(w.get('pts') or [])],
              'batch': w.get('batch')} for w in plan.get('wires', [])]
    labels = [{'net': l.get('net'), 'ref': l.get('ref'), 'pin': l.get('pin')} for l in plan.get('labels', [])]
    flags = [{'x': round(f.get('x', 0) - shift[0], 6), 'y': round(f.get('y', 0) - shift[1], 6), 'batch': f.get('batch')} for f in plan.get('flags', [])]
    return {'targetNetlistHash': h(plan.get('targetNetlist')), 'ncHash': h(plan.get('nc')), 'partsHash': h(parts),
            'wiresHash': h(wires), 'labelsHash': h(labels), 'flagsHash': h(flags),
            'pinRotHash': h(plan.get('pinRot')), 'pinCount': sum(len(v) for v in (plan.get('pins') or {}).values()),
            'batchesHash': h(plan.get('batches')), 'blocksHash': h(plan.get('blocks'))}


def fit_plan(plan):
    """Compute + apply the minimal rigid shift. Returns (fitted_plan_or_None, report)."""
    from . import plancheck
    pb, keepouts, contract_issues = frame.get_contract(plan)
    before = frame.frame_issues(plan)
    rep = {'schema': 'fit-layout-report/1', 'ok': False, 'status': 'BLOCKED',
           'before': {'pageBounds': pb, 'keepouts': keepouts, 'contractIssues': contract_issues,
                      'frameIssues': len(before), 'codes': _codes(before),
                      'samples': [i['message'] for i in before[:12]]},
           'pageBounds': pb, 'keepoutIds': [k['id'] for k in (keepouts or [])]}
    if pb is None:
        rep['blockedReason'] = 'NO_VERIFIED_PAGE_BOUNDS: cannot fit without verified pageBounds/keepouts'
        return None, rep
    region = feasible_region(plan, pb, keepouts)
    rep['feasibleRegionRectangles'] = len(region)
    if not region:
        rep['blockedReason'] = 'NO_FEASIBLE_TRANSLATION: content cannot fit by a rigid shift (no scaling / no deletion allowed)'
        rep['blocked'] = True
        return None, rep
    chosen = None
    for (dx, dy) in _candidate_points(region):
        cand = apply_shift(plan, dx, dy, recompute_hash=True)
        if not frame.frame_issues(cand):
            issues2, _ = plancheck.validate_plan(cand)
            if not issues2:
                chosen = (dx, dy, cand, issues2)
                break
            last_issues = issues2
    if chosen is None:
        rep['blockedReason'] = 'FEASIBLE_REGION_FOUND_BUT_CANDIDATE_STILL_INVALID'
        return None, rep
    dx, dy, cand, _ = chosen
    after = frame.frame_issues(cand)
    fp_before = _electrical_fingerprint(plan)
    fp_after = _electrical_fingerprint(cand, shift=(dx, dy))
    rep.update({
        'ok': True, 'status': 'FITTED',
        'shift': {'dx': round(dx, 6), 'dy': round(dy, 6), 'distance': round(math.hypot(dx, dy), 6)},
        'after': {'frameIssues': len(after), 'codes': _codes(after),
                  'validationIssues': len(plancheck.validate_plan(cand)[0])},
        'planHashBefore': plan.get('meta', {}).get('planHash'),
        'planHashAfter': cand.get('meta', {}).get('planHash'),
        'planHashRecomputed': plancheck.plan_hash(cand) == cand.get('meta', {}).get('planHash'),
        'netlistUnchanged': fp_before['targetNetlistHash'] == fp_after['targetNetlistHash'],
        'electricalInvariants': {'before': fp_before, 'after': fp_after,
                                 'unchanged': {k: fp_before[k] == fp_after[k] for k in fp_before}},
        'relativePositionsPreserved': _rel_pairs_preserved(plan, cand, dx, dy),
        'moved': {'parts': len(cand.get('parts', [])), 'pins': fp_after['pinCount'], 'bodies': len(cand.get('bodies') or {}),
                  'wires': len(cand.get('wires', [])), 'flags': len(cand.get('flags', [])),
                  'labels': len(cand.get('labels', []))},
        'note': 'rigid translation only: no scaling, no deletion, no threshold/keepout change; targetNetlist/nc/pinRot/batches/blocks untouched',
    })
    return cand, rep


def _codes(issues):
    out = []
    for i in issues:
        if i['code'] not in out:
            out.append(i['code'])
    return out


def _rel_pairs_preserved(plan, cand, dx, dy):
    a = {q['ref']: (q['x'], q['y'], q['rot']) for q in plan.get('parts', [])}
    b = {q['ref']: (q['x'], q['y'], q['rot']) for q in cand.get('parts', [])}
    if set(a) != set(b):
        return False
    refs = sorted(a)
    for i in range(len(refs)):
        for j in range(i + 1, len(refs)):
            r1, r2 = refs[i], refs[j]
            if abs((a[r2][0] - a[r1][0]) - (b[r2][0] - b[r1][0])) > 1e-6 or abs((a[r2][1] - a[r1][1]) - (b[r2][1] - b[r1][1])) > 1e-6:
                return False
            if a[r1][2] != b[r1][2] or a[r2][2] != b[r2][2]:
                return False
    return True
