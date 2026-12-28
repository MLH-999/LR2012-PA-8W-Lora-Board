# -*- coding: utf-8 -*-
"""compact.py — v3.3 deterministic block-aware compaction (`compact-layout`).

Goal: fix the "M3.1F parts scattered all over the page" problem.  Parts are organised by their
functional block around the anchor block; the anchor block (main chip / largest block) stays put.

CONNECTIVITY-PRESERVING BY CONSTRUCTION: only RIGID TRANSLATIONS of whole blocks are allowed.
Every wire / flag / label of a block moves with that block, so every pin<->wire relation inside the
block is unchanged.  If any wire touches pins of two different blocks (a cross-block wire), a rigid
block move would break it -> BLOCKED (never "compress parts and break the wiring").
Label text boxes (empirical textmodel) are part of each block's geometry, so text is kept inside the
block footprint (text boxes are never left behind / overlapping another block).

Constraints (configurable):
  --part-gap N        minimum gap between any two part bodies after compaction (default 20)
  --block-gap N       minimum gap between block footprints (bbox incl. wires/labels/flags/text) (default 30)
  --grid N            placement grid for block footprint origins (default 10)
  --max-occupancy F   max (envelope bbox area / pageBounds area) after compaction (default 0.60)
  --anchor BLOCK      anchor block id (default: block with most parts; ties -> first block)

If any constraint / keepout / validate (netlist, connectivity simulation, text) cannot be met ->
BLOCKED (exit 2); the input plan is never written; no scaling, no part deletion.
"""
import copy
import math

from . import frame, textmodel
from . import fit as _fit

DEFAULTS = {'part_gap': 20.0, 'block_gap': 30.0, 'grid': 10.0, 'max_occupancy': 0.60}


def _ov(a, b, tol=0.01):
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return w > tol and h > tol


def _seg_pt(a, b, p, tol=0.6):
    vx, vy = b[0] - a[0], b[1] - a[1]
    L2 = vx * vx + vy * vy
    if L2 < 1e-12:
        return math.hypot(p[0] - a[0], p[1] - a[1]) <= tol
    t = max(0.0, min(1.0, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / L2))
    return math.hypot(a[0] + t * vx - p[0], a[1] + t * vy - p[1]) <= tol


def _wire_pin_blocks(plan, w, pin_index):
    """Blocks whose pins are touched by this wire's endpoints (tolerance 0.6)."""
    blocks = set()
    pts = w.get('pts') or []
    for e in ([pts[0], pts[1]] if len(pts) >= 2 else [], [pts[-2], pts[-1]] if len(pts) >= 2 else []):
        for ref in pin_index.get((round(e[0], 1), round(e[1], 1)), []):
            blocks.add(ref)
    return blocks


def attribute(plan):
    """Assign every part / wire / flag / label to a block; detect cross-block wires.

    Returns (map, problems) where map = {'blocks': {block: {'parts':[...], 'wires':[...], 'flags':[...], 'labels':[...]}},
                                         'partBlock': {ref: block}}
    """
    probs = []
    parts = {p['ref']: p for p in plan.get('parts', [])}
    blocks = [b.get('id') for b in (plan.get('blocks') or []) if isinstance(b, dict) and b.get('id')]
    blockSet = set(blocks)
    partBlock = {}
    for p in plan.get('parts', []):
        b = p.get('block')
        if b not in blockSet:
            # fall back to blocks[].refs
            for bb in plan.get('blocks') or []:
                if p['ref'] in (bb.get('refs') or []):
                    b = bb.get('id'); break
        if b not in blockSet:
            probs.append({'code': 'BLOCK_ATTRIBUTION_MISSING', 'ref': p['ref'], 'message': 'part %s has no attributable block' % p['ref']})
            continue
        partBlock[p['ref']] = b
    groups = {b: {'parts': [], 'wires': [], 'flags': [], 'labels': []} for b in blocks}
    for ref in parts:
        if ref in partBlock:
            groups[partBlock[ref]]['parts'].append(ref)
    # pin index (1 decimal key like atomic)
    pin_index = {}
    for ref, pm in (plan.get('pins') or {}).items():
        if isinstance(pm, dict):
            for pn, xy in pm.items():
                if isinstance(xy, (list, tuple)) and len(xy) == 2:
                    pin_index.setdefault((round(xy[0], 1), round(xy[1], 1)), []).append(ref)
    wires = plan.get('wires') or []
    wireBlock = {}
    for wi, w in enumerate(wires):
        if not isinstance(w, dict):
            continue
        touched = {partBlock[r] for r in _wire_pin_blocks(plan, w, pin_index) if r in partBlock}
        batch = w.get('batch')
        batchBlk = batch if isinstance(batch, str) and batch in blockSet else None
        if len(touched) > 1:
            probs.append({'code': 'CROSS_BLOCK_WIRE', 'wire': wi, 'blocks': sorted(touched),
                          'message': 'wire %d (%s) touches pins of blocks %s -> a rigid block move would break it' % (wi, w.get('why', ''), sorted(touched))})
            continue
        if len(touched) == 1:
            b = list(touched)[0]
            if batchBlk and batchBlk != b:
                probs.append({'code': 'WIRE_BLOCK_CONFLICT', 'wire': wi, 'pinBlock': b, 'batchBlock': batchBlk,
                              'message': 'wire %d touches pins of block %s but is batched in %s' % (wi, b, batchBlk)})
                continue
            wireBlock[wi] = b
        else:
            if batchBlk:
                wireBlock[wi] = batchBlk
            else:
                probs.append({'code': 'WIRE_UNATTRIBUTED', 'wire': wi, 'message': 'wire %d touches no pin and has no block batch -> cannot attribute' % wi})
                continue
        groups[wireBlock[wi]]['wires'].append(wi)
    # flags: attach to the wire it sits on, else batch
    flags = plan.get('flags') or []
    for fi, f in enumerate(flags):
        if not isinstance(f, dict):
            continue
        p = (f.get('x'), f.get('y'))
        hit = None
        for wi, w in enumerate(wires):
            if wi not in wireBlock:
                continue
            pts = w.get('pts') or []
            for k in range(0, len(pts) - 3, 2):
                if _seg_pt((pts[k], pts[k + 1]), (pts[k + 2], pts[k + 3]), p):
                    hit = wi; break
            if hit is not None:
                break
        if hit is None:
            batch = f.get('batch')
            if isinstance(batch, str) and batch in blockSet:
                groups[batch]['flags'].append(fi)
                continue
            probs.append({'code': 'FLAG_UNATTRIBUTED', 'flag': fi, 'message': 'flag %d touches no attributable wire and has no block batch' % fi})
            continue
        groups[wireBlock[hit]]['flags'].append(fi)
    # labels: by their pin's part block (auto lead & text box move with the pin)
    for li, lab in enumerate(plan.get('labels') or []):
        if not isinstance(lab, dict):
            continue
        b = partBlock.get(lab.get('ref'))
        if b is None:
            probs.append({'code': 'LABEL_UNATTRIBUTED', 'label': li, 'message': 'label %d pin %s.%s has no block' % (li, lab.get('ref'), lab.get('pin'))})
            continue
        groups[b]['labels'].append(li)
    return {'blocks': groups, 'partBlock': partBlock, 'wireBlock': wireBlock}, probs


def _block_geometry(plan, g, grp):
    """All geometry of one block: bodies, pin bars, wires, flag boxes, label leads + label text boxes."""
    rects = []   # [x0,y0,x1,y1]
    bodies = plan.get('bodies') or {}
    pins = plan.get('pins') or {}
    pinrot = plan.get('pinRot') or {}
    for ref in grp['parts']:
        if isinstance(bodies.get(ref), list) and len(bodies[ref]) == 4:
            rects.append(list(bodies[ref]))
        for pn, xy in (pins.get(ref) or {}).items():
            rects.append(frame.pin_rect(xy, pinrot.get('%s.%s' % (ref, pn), 0)))
    for wi in grp['wires']:
        pts = plan['wires'][wi].get('pts') or []
        for k in range(0, len(pts) - 3, 2):
            rects.append([min(pts[k], pts[k + 2]), min(pts[k + 1], pts[k + 3]), max(pts[k], pts[k + 2]), max(pts[k + 1], pts[k + 3])])
    for fi in grp['flags']:
        f = plan['flags'][fi]
        rects.append(frame.flag_rect(f['x'], f['y']))
    for li in grp['labels']:
        lab = plan['labels'][li]
        xy = (pins.get(lab.get('ref')) or {}).get(lab.get('pin'))
        if xy:
            a, b = frame.label_lead((xy[0], xy[1]), pinrot.get('%s.%s' % (lab.get('ref'), lab.get('pin')), 0))
            rects.append([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])])
            box, _ = textmodel.label_text_box(plan, lab)
            if box:
                rects.append(list(box))
    if not rects:
        return None
    return [min(r[0] for r in rects), min(r[1] for r in rects), max(r[2] for r in rects), max(r[3] for r in rects)]


def _bbox(rects):
    if not rects:
        return None
    return [min(r[0] for r in rects), min(r[1] for r in rects), max(r[2] for r in rects), max(r[3] for r in rects)]


def occupancy(plan):
    """Envelope (bbox of all part bodies) / pageBounds area — the 'spread' metric."""
    bd = [r for r in (plan.get('bodies') or {}).values() if isinstance(r, list) and len(r) == 4]
    pb = plan.get('pageBounds')
    if not bd or not (isinstance(pb, list) and len(pb) == 4):
        return None
    env = _bbox(bd)
    area = (env[2] - env[0]) * (env[3] - env[1])
    page = (pb[2] - pb[0]) * (pb[3] - pb[1])
    return {'envelope': [round(v, 2) for v in env], 'envelopeArea': round(area, 1), 'pageArea': round(page, 1),
            'occupancy': round(area / page, 5) if page > 0 else None,
            'spanX': round(env[2] - env[0], 2), 'spanY': round(env[3] - env[1], 2)}


def _min_body_gap(plan):
    bd = [(k, r) for k, r in (plan.get('bodies') or {}).items() if isinstance(r, list) and len(r) == 4]
    best = (1e9, None)
    for i in range(len(bd)):
        for j in range(i + 1, len(bd)):
            a, b = bd[i][1], bd[j][1]
            dx = max(a[0] - b[2], b[0] - a[2], 0.0); dy = max(a[1] - b[3], b[1] - a[3], 0.0)
            g = math.hypot(dx, dy)
            if g < best[0]:
                best = (g, (bd[i][0], bd[j][0]))
    return (round(best[0], 2) if best[1] else None), best[1]


def compact_plan(plan, part_gap=None, block_gap=None, grid=None, max_occupancy=None, anchor=None):
    """Return (compacted_plan_or_None, report)."""
    from . import plancheck
    opt = dict(DEFAULTS)
    for k, v in (('part_gap', part_gap), ('block_gap', block_gap), ('grid', grid), ('max_occupancy', max_occupancy)):
        if v is not None:
            opt[k] = float(v)
    opt['grid'] = max(1.0, opt['grid'])
    pb, keepouts, contract = frame.get_contract(plan)
    rep = {'schema': 'compact-layout-report/1', 'ok': False, 'status': 'BLOCKED', 'constraints': opt,
           'before': {'occupancy': occupancy(plan), 'minBodyGap': _min_body_gap(plan)[0]},
           'blockShifts': [], 'note': 'rigid block translations only; no scaling, no part deletion; wires/flags/labels move with their block'}
    if pb is None:
        rep['blockedReason'] = 'NO_VERIFIED_PAGE_BOUNDS'
        return None, rep
    attr, probs = attribute(plan)
    if probs:
        rep['blockedReason'] = 'BLOCK_ATTRIBUTION_FAILED'
        rep['attributionProblems'] = probs[:20]
        return None, rep
    groups = attr['blocks']
    if anchor is not None:
        if anchor not in groups:
            rep['blockedReason'] = 'ANCHOR_UNKNOWN: %r' % (anchor,)
            return None, rep
        anchorBlock = anchor
    else:
        anchorBlock = max(groups, key=lambda b: (len(groups[b]['parts']), -list(groups).index(b)))
    # orig bboxes
    ob = {b: _block_geometry(plan, groups[b], groups[b]) for b in groups}
    if any(v is None for v in ob.values()):
        rep['blockedReason'] = 'BLOCK_WITH_NO_GEOMETRY'
        return None, rep
    # parts bodies per block (actual rects for gap checks)
    bodies = plan.get('bodies') or {}
    blk_bodies = {b: [bodies[r] for r in groups[b]['parts'] if isinstance(bodies.get(r), list)] for b in groups}
    # anchor stays at its current footprint
    placed = {anchorBlock: list(ob[anchorBlock])}
    shift = {anchorBlock: (0.0, 0.0)}
    order = sorted([b for b in groups if b != anchorBlock], key=lambda b: (-len(groups[b]['parts']), ob[b][0], b))
    grid = opt['grid']; bg = opt['block_gap']; pg = opt['part_gap']
    xmin, ymin = pb[0], pb[1]
    xmax = pb[2]; ymax = pb[3]

    def rect_ok(cand, b):
        if cand[0] < xmin - 1e-9 or cand[1] < ymin - 1e-9 or cand[2] > xmax + 1e-9 or cand[3] > ymax + 1e-9:
            return False
        for k in keepouts:
            if _ov(cand, k['rect']):
                return False
        for pb2, pr in placed.items():
            # block gap: bbox gap (chebyshev-expanded) must be >= bg (allow bbox touch only if bg<=0)
            dx = max(pr[0] - cand[2], cand[0] - pr[2], 0.0); dy = max(pr[1] - cand[3], cand[1] - pr[3], 0.0)
            if dx < bg - 1e-9 and dy < bg - 1e-9:
                return False
            # part body gap: every body of b vs every placed body >= pg (euclid)
            for r1 in blk_bodies[b]:
                for r2 in blk_bodies[pb2]:
                    ddx = max(r1[0] - r2[2], r2[0] - r1[2], 0.0); ddy = max(r1[1] - r2[3], r2[1] - r1[3], 0.0)
                    if math.hypot(ddx, ddy) < pg - 1e-9:
                        return False
        return True

    for b in order:
        w = ob[b][2] - ob[b][0]; h = ob[b][3] - ob[b][1]
        best = None
        # search grid-aligned footprint origins across the safe area (bounded to keep it fast)
        ys = [round(ymin / grid) * grid + i * grid for i in range(int((ymax - ymin) // grid) + 1)]
        xs = [round(xmin / grid) * grid + i * grid for i in range(int((xmax - xmin) // grid) + 1)]
        ys = [y for y in ys if y >= ymin - 1e-9 and y + h <= ymax + 1e-9]
        xs = [x for x in xs if x >= xmin - 1e-9 and x + w <= xmax + 1e-9]
        for y0 in ys:
            for x0 in xs:
                cand = [x0, y0, x0 + w, y0 + h]
                if not rect_ok(cand, b):
                    continue
                env = _bbox(list(placed.values()) + [cand])
                area = (env[2] - env[0]) * (env[3] - env[1])
                ccx, ccy = (cand[0] + cand[2]) / 2.0, (cand[1] + cand[3]) / 2.0
                acx, acy = (placed[anchorBlock][0] + placed[anchorBlock][2]) / 2.0, (placed[anchorBlock][1] + placed[anchorBlock][3]) / 2.0
                key = (round(area, 3), round(math.hypot(ccx - acx, ccy - acy), 3), round(cand[0], 2), round(cand[1], 2))
                if best is None or key < best[0]:
                    best = (key, cand)
        if best is None:
            rep['blockedReason'] = 'NO_FEASIBLE_PLACEMENT_FOR_BLOCK:%s' % b
            rep['placedSoFar'] = {k: [round(v, 2) for v in vv] for k, vv in placed.items()}
            return None, rep
        _, cand = best
        placed[b] = cand
        shift[b] = (round(cand[0] - ob[b][0], 4), round(cand[1] - ob[b][1], 4))
    # ---- apply rigid shifts per block
    newp = copy.deepcopy(plan)
    for b, (dx, dy) in shift.items():
        if abs(dx) < 1e-9 and abs(dy) < 1e-9:
            continue
        g = groups[b]
        for ref in g['parts']:
            q = next(x for x in newp['parts'] if x['ref'] == ref)
            q['x'] = round(q['x'] + dx, 6); q['y'] = round(q['y'] + dy, 6)
            if ref in newp.get('pins', {}):
                for pn, xy in newp['pins'][ref].items():
                    newp['pins'][ref][pn] = [round(xy[0] + dx, 6), round(xy[1] + dy, 6)]
            if ref in newp.get('bodies', {}):
                r = newp['bodies'][ref]
                newp['bodies'][ref] = [round(r[0] + dx, 6), round(r[1] + dy, 6), round(r[2] + dx, 6), round(r[3] + dy, 6)]
        for wi in g['wires']:
            w = newp['wires'][wi]; pts = w.get('pts') or []
            w['pts'] = [round(v + (dx if i % 2 == 0 else dy), 6) for i, v in enumerate(pts)]
        for fi in g['flags']:
            f = newp['flags'][fi]; f['x'] = round(f['x'] + dx, 6); f['y'] = round(f['y'] + dy, 6)
    newp.setdefault('meta', {})['planHash'] = plancheck.plan_hash(newp)
    after_occ = occupancy(newp)
    mbg, pair = _min_body_gap(newp)
    rep['blockShifts'] = {b: {'dx': shift[b][0], 'dy': shift[b][1], 'before': [round(v, 2) for v in ob[b]], 'after': [round(v, 2) for v in placed[b]]} for b in groups}
    rep['anchorBlock'] = anchorBlock
    rep['after'] = {'occupancy': after_occ, 'minBodyGap': mbg, 'minBodyGapPair': pair}
    rep['planHashBefore'] = plan.get('meta', {}).get('planHash'); rep['planHashAfter'] = newp['meta']['planHash']
    rep['planHashRecomputed'] = newp['meta']['planHash'] == plancheck.plan_hash(newp)
    rep['wireTotalLengthBefore'] = round(_wire_len(plan), 3); rep['wireTotalLengthAfter'] = round(_wire_len(newp), 3)
    rep['netlistUnchanged'] = plan.get('targetNetlist') == newp.get('targetNetlist')
    rep['blockAttribution'] = {b: {'parts': groups[b]['parts'], 'wires': groups[b]['wires'], 'flags': groups[b]['flags'], 'labels': groups[b]['labels']} for b in groups}
    # ---- constraint checks
    reasons = []
    if after_occ is None or after_occ['occupancy'] is None:
        reasons.append('OCCUPANCY_UNAVAILABLE')
    elif after_occ['occupancy'] > opt['max_occupancy'] + 1e-9:
        reasons.append('MAX_OCCUPANCY_EXCEEDED: %.4f > %.4f' % (after_occ['occupancy'], opt['max_occupancy']))
    if mbg is None or mbg < opt['part_gap'] - 1e-9:
        reasons.append('PART_GAP_VIOLATED: %.2f < %.2f (%s)' % (mbg if mbg is not None else -1, opt['part_gap'], pair))
    # block gap check on final placed bboxes
    bl = list(placed)
    for i in range(len(bl)):
        for j in range(i + 1, len(bl)):
            a, c = placed[bl[i]], placed[bl[j]]
            dx = max(a[0] - c[2], c[0] - a[2], 0.0); dy = max(a[1] - c[3], c[1] - a[3], 0.0)
            if min(dx, dy) < 0 and math.hypot(dx, dy) < opt['block_gap'] - 1e-9:
                reasons.append('BLOCK_GAP_VIOLATED: %s/%s' % (bl[i], bl[j]))
    iss, _st = plancheck.validate_plan(newp)
    rep['after']['validationIssues'] = len(iss)
    rep['after']['codes'] = sorted(set(x['code'] for x in iss))[:12]
    if iss:
        reasons.append('VALIDATION_FAILED_AFTER_COMPACT: %s' % rep['after']['codes'])
    if reasons:
        rep['blockedReason'] = '; '.join(reasons)[:400]
        return None, rep
    rep['ok'] = True; rep['status'] = 'COMPACTED'
    rep['note'] = 'compacted by rigid block translations only (anchor block fixed); constraints satisfied; validate clean'
    return newp, rep


def _wire_len(plan):
    t = 0.0
    for w in plan.get('wires', []):
        pts = w.get('pts') or []
        for k in range(0, len(pts) - 3, 2):
            t += math.hypot(pts[k + 2] - pts[k], pts[k + 3] - pts[k + 1])
    return t
