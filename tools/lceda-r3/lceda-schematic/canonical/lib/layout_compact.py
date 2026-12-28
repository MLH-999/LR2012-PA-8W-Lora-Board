# -*- coding: utf-8 -*-
"""layout_compact.py — rc27 stable-fix: default functional-block compact layout gate.

The old `autoplace.autoplace()` only packed parts in parts-list shelf order; and the executor skipped
all placement when `plan.wires` was non-empty (or `meta.autoplace.status=='PLACED'`).
This module is the default pre-write gate used by run_eda.prepare_effective_plan():

  * functional blocks (plan.blocks) are the placement units, anchored on the main IC block;
  * main-IC block stays put; other blocks are placed from the measured safe area (pageBounds +
    keepouts) with a deterministic bounded grid search, preferring the default signal-flow order
    input -> power/main -> feedback/control -> output -> indicator;
  * layoutIntent.parts[].near (and priorities) are honoured as tie-break hints;
  * wire-less / flag-less blocks may first compact their parts around the block anchor; every internal
    translation is recorded, body size/rotation/netlist stay unchanged, and labels follow ref/pin geometry;
  * whole blocks (parts + pins + bodies + wires + flags + labels) then move by ONE rigid translation,
    so pin<->wire connectivity and targetNetlist are unchanged (never scaling / rotating / rewiring);
  * layoutIntent.parts[].near is a hard per-part / per-pin maxNearGap=120 gate, not just a soft score;
  * a plan already within all thresholds (including near) is NOT moved and its planHash is NOT changed;
  * `plan.wires` is no longer a reason to skip: intra-block wires move with their block; a
    cross-block wire cannot be moved safely -> CROSS_BLOCK_WIRE / BLOCK_COMPACT_FAILED (fail closed);
  * after compaction still over the thresholds -> MAX_LAYOUT_SPREAD (fail closed).

Default thresholds (configurable, never silently relaxed):
    maxLayoutEnvelopeRatio = 0.75     (overall envelope area / pageBounds area)
    maxBlockGap           = 120.0     (max over blocks of nearest-neighbour block-envelope gap)
`maxBlockGap` is a *nearest-neighbour* gap: a block is "isolated" only when it is farther than the
limit from EVERY other block.  This is not pairwise-all-blocks and not parts-area ratio, so a small
circuit solidly packed in one corner is NOT misread as scattered.
"""
import copy
import math
import re

from . import frame, textmodel, plancheck, compact

SCHEMA = 'layout-quality/1'
DEFAULT_MAX_LAYOUT_ENVELOPE_RATIO = 0.75
DEFAULT_MAX_BLOCK_GAP = 120.0
DEFAULT_MAX_NEAR_GAP = 120.0
DEFAULT_MIN_BLOCK_GAP = 16.0
DEFAULT_MIN_PART_GAP = 12.0
DEFAULT_GRID = 10.0
MAX_CANDIDATES_PER_BLOCK = 30000       # explicit search bound (deterministic)
MAX_CANDIDATES_PER_PART = 5000         # bounded local compaction; no unbounded optimisation

_STAGE_PATTERNS = [
    (0, re.compile(r'input|usb|pwr[_\-\s]?in|power[_\-\s]?in|battery|\bbat\b|protect|filter|输入|保护|滤波', re.I)),
    (1, re.compile(r'boost|buck|dcdc|dc[-\s]?dc|converter|power|main|core|mcu|ldo|vcap|主功率|主控|主芯片|主电源|功率级', re.I)),
    (2, re.compile(r'feedback|\bfb\b|comp|uvlo|enable|\ben\b|\bss\b|soft[_\-\s]?start|reset|boot|osc|clock|hse|lse|swd|反馈|补偿|控制|定时|时钟|复位', re.I)),
    (3, re.compile(r'output|vout|\bout\b|rect|load|connector|输出|整流|负载', re.I)),
    (4, re.compile(r'indicator|\bind\b|led|status|指示|状态灯', re.I)),
]


def _cfg_num(cfg, names, default):
    for n in names:
        if n in cfg and cfg[n] is not None:
            try:
                return float(cfg[n])
            except Exception:
                pass
    return float(default)


def thresholds(cfg=None):
    cfg = cfg or {}
    return {
        'maxLayoutEnvelopeRatio': _cfg_num(cfg, ('maxLayoutEnvelopeRatio', 'layoutMaxEnvelopeRatio'), DEFAULT_MAX_LAYOUT_ENVELOPE_RATIO),
        'maxBlockGap': _cfg_num(cfg, ('maxBlockGap', 'layoutMaxBlockGap'), DEFAULT_MAX_BLOCK_GAP),
        'maxNearGap': _cfg_num(cfg, ('maxNearGap', 'layoutMaxNearGap'), DEFAULT_MAX_NEAR_GAP),
        'minBlockGap': _cfg_num(cfg, ('minBlockGap', 'layoutMinBlockGap'), DEFAULT_MIN_BLOCK_GAP),
        'minPartGap': _cfg_num(cfg, ('minPartGap', 'layoutMinPartGap'), DEFAULT_MIN_PART_GAP),
        'grid': _cfg_num(cfg, ('layoutGrid',), DEFAULT_GRID),
    }


def _rect_gap(a, b):
    """Chebyshev gap between two rects (0 when overlapping/touching)."""
    dx = max(a[0] - b[2], b[0] - a[2], 0.0)
    dy = max(a[1] - b[3], b[1] - a[3], 0.0)
    return max(dx, dy)


def _ov(a, b, tol=0.01):
    return min(a[2], b[2]) - max(a[0], b[0]) > tol and min(a[3], b[3]) - max(a[1], b[1]) > tol


def _block_stage(plan, bid):
    """Best-effort stage: block id first, then layoutIntent.group role/placement, then purpose."""
    li = plan.get('layoutIntent') if isinstance(plan.get('layoutIntent'), dict) else {}
    gi = (li.get('groups') or {}).get(bid) if isinstance(li.get('groups'), dict) else None
    fields = [str(bid)]
    if isinstance(gi, dict):
        fields.append(' '.join(str(gi.get(k, '')) for k in ('role', 'placement', 'notes')))
    blk = next((b for b in plan.get('blocks') or [] if isinstance(b, dict) and b.get('id') == bid), {})
    fields.append(str(blk.get('purpose', '')))
    for text in fields:
        for st, pat in _STAGE_PATTERNS:
            if pat.search(text or ''):
                return st
    return None


def _part_pin_count(plan, ref):
    pm = (plan.get('pins') or {}).get(ref)
    return len(pm) if isinstance(pm, dict) else 0


def _anchor_ref(plan, refs):
    """Core IC of a block: prefer U<n> (most pins), else the part with most pins."""
    def key(r):
        return (1 if re.match(r'^U\d+$', r) else 0, _part_pin_count(plan, r), r)
    return max(refs, key=key) if refs else None


def _block_groups(plan, attr):
    """Blocks in plan order -> refs / attributed geometry groups."""
    out = {}
    for b in plan.get('blocks') or []:
        if isinstance(b, dict) and b.get('id'):
            out[str(b['id'])] = {'refs': [r for r in (b.get('refs') or []) if isinstance(r, str)],
                                 'purpose': str(b.get('purpose') or '')}
    return out


def _envelopes(plan, attr, blocks):
    env = {}
    for bid in blocks:
        grp = attr.get('blocks', {}).get(bid) if attr else None
        if not grp:
            grp = {'parts': blocks[bid]['refs'], 'wires': [], 'flags': [], 'labels': []}
        r = compact._block_geometry(plan, grp, grp)
        if r is None:
            bd = [(plan.get('bodies') or {}).get(x) for x in blocks[bid]['refs']]
            bd = [x for x in bd if isinstance(x, list) and len(x) == 4]
            r = [min(x[0] for x in bd), min(x[1] for x in bd), max(x[2] for x in bd), max(x[3] for x in bd)] if bd else None
        env[bid] = r
    return env


def _body_overlaps(plan):
    bd = [(k, r) for k, r in (plan.get('bodies') or {}).items() if isinstance(r, list) and len(r) == 4]
    out = []
    for i in range(len(bd)):
        for j in range(i + 1, len(bd)):
            if _ov(bd[i][1], bd[j][1]):
                out.append([bd[i][0], bd[j][0]])
    return out


def _euclid_rect_gap(a, b):
    """Physical body-to-body gap; zero only when rectangles touch/overlap."""
    dx = max(a[0] - b[2], b[0] - a[2], 0.0)
    dy = max(a[1] - b[3], b[1] - a[3], 0.0)
    return math.hypot(dx, dy)


def _point_rect_gap(point, rect):
    x, y = point
    dx = max(rect[0] - x, x - rect[2], 0.0)
    dy = max(rect[1] - y, y - rect[3], 0.0)
    return math.hypot(dx, dy)


def _near_gap(plan, ref, target, source_body=None):
    """Gap for one layoutIntent near token, including REF.PIN targets."""
    bodies = plan.get('bodies') or {}
    pins = plan.get('pins') or {}
    sb = source_body if source_body is not None else bodies.get(ref)
    if not isinstance(sb, list) or len(sb) != 4:
        return None
    target = str(target)
    if target in bodies:
        tb = bodies.get(target)
        return _euclid_rect_gap(sb, tb) if isinstance(tb, list) and len(tb) == 4 else None
    if '.' in target:
        tr, tp = target.split('.', 1)
        xy = (pins.get(tr) or {}).get(tp)
        if isinstance(xy, (list, tuple)) and len(xy) == 2:
            return _point_rect_gap(xy, sb)
    return None


def _near_intents(plan, cfg=None):
    """Return hard, measurable near-intent results (not merely placement score hints)."""
    th = thresholds(cfg)
    li = plan.get('layoutIntent') if isinstance(plan.get('layoutIntent'), dict) else {}
    lip = li.get('parts') if isinstance(li.get('parts'), dict) else {}
    out = []
    for ref, ent in lip.items():
        if not isinstance(ent, dict):
            continue
        for target in ent.get('near') or []:
            if str(target).split('.', 1)[0] == ref:
                continue
            gap = _near_gap(plan, ref, target)
            out.append({
                'ref': ref, 'target': str(target), 'gap': round(gap, 3) if gap is not None else None,
                'limit': th['maxNearGap'], 'ok': gap is not None and gap <= th['maxNearGap'] + 1e-9,
            })
    return out


def _block_metrics(env, thresholds_=None):
    """block envelope gaps.  maxBlockGap = max over blocks of the nearest-other-block gap."""
    ids = [b for b in env if env[b]]
    nearest = {}
    allg = {}
    for a in ids:
        best = None
        for b in ids:
            if b == a:
                continue
            g = round(_rect_gap(env[a], env[b]), 3)
            allg['%s|%s' % (a, b)] = g
            if best is None or g < best[0]:
                best = (g, b)
        if best is not None:
            nearest[a] = {'block': best[1], 'gap': best[0]}
    if nearest:
        worst = max(nearest, key=lambda k: (nearest[k]['gap'], k))
        maxgap = nearest[worst]['gap']
        worstpair = [worst, nearest[worst]['block']]
    else:
        maxgap = 0.0
        worstpair = []
    return {'nearestBlockGap': nearest, 'maxBlockGap': maxgap, 'maxBlockGapPair': worstpair,
            'blockGaps': allg}


def evaluate(plan, cfg=None, attr=None, issues=None, extra=None):
    """Return layout-quality/1 report (no mutation)."""
    th = thresholds(cfg)
    if attr is None:
        try:
            attr, _probs = compact.attribute(plan)
        except Exception:
            attr = None
    blocks = _block_groups(plan, attr)
    env = _envelopes(plan, attr, blocks)
    if issues is None:
        try:
            issues = plancheck.validate_plan(plan)[0]
        except Exception as e:
            issues = [{'code': 'VALIDATE_CRASH', 'message': str(e)[:180]}]
    codes = sorted(set(i.get('code', '') for i in issues))
    bd = [r for r in (plan.get('bodies') or {}).values() if isinstance(r, list) and len(r) == 4]
    pb = plan.get('pageBounds')
    if pb and len(pb) == 4 and len(pb) == 4:
        page_area = (pb[2] - pb[0]) * (pb[3] - pb[1])
    else:
        page_area = 0.0
    ev = [v for v in env.values() if v]
    if ev:
        whole = [min(v[0] for v in ev), min(v[1] for v in ev), max(v[2] for v in ev), max(v[3] for v in ev)]
    elif bd:
        whole = [min(v[0] for v in bd), min(v[1] for v in bd), max(v[2] for v in bd), max(v[3] for v in bd)]
    else:
        whole = None
    env_area = (whole[2] - whole[0]) * (whole[3] - whole[1]) if whole else 0.0
    ratio = (env_area / page_area) if page_area > 0 else None
    gm = _block_metrics(env)
    near = _near_intents(plan, cfg)
    near_bad = [n for n in near if not n['ok']]
    bo = _body_overlaps(plan)
    title = any('KEEPOUT' in c for c in codes)
    oob = any('OUT_OF_BOUNDS' in c for c in codes)
    lbl = any(c in ('LABEL_TEXT_OVERLAP', 'TEXT_BODY_OVERLAP', 'TEXT_OUT_OF_BOUNDS', 'TEXT_KEEPOUT') for c in codes)
    fail_codes = []
    if ratio is None or ratio > th['maxLayoutEnvelopeRatio'] + 1e-9:
        fail_codes.append('MAX_LAYOUT_ENVELOPE_RATIO')
        fail_codes.append('MAX_LAYOUT_SPREAD')
    if gm['maxBlockGap'] > th['maxBlockGap'] + 1e-9:
        fail_codes.append('MAX_BLOCK_GAP')
        fail_codes.append('MAX_LAYOUT_SPREAD')
    if near_bad:
        fail_codes.append('NEAR_INTENT_VIOLATION')
        fail_codes.append('MAX_LAYOUT_SPREAD')
    if bo:
        fail_codes.append('BODY_OVERLAP')
    if title:
        fail_codes.append('TITLE_BLOCK_KEEPOUT')
    if oob:
        fail_codes.append('OUT_OF_BOUNDS')
    if lbl:
        fail_codes.append('LABEL_TEXT_OVERLAP')
    # full validate (other than layout metrics) must be clean for "ok"; the caller only invokes
    # this gate for structurally valid plans.
    if codes:
        fail_codes.append('VALIDATION_ISSUES')
    ok = not fail_codes
    blocks_report = []
    for bid, b in blocks.items():
        r = env.get(bid)
        ar = _anchor_ref(plan, b['refs'])
        blocks_report.append({
            'id': bid, 'refs': b['refs'], 'purpose': b.get('purpose', ''),
            'anchor': ar, 'anchorRef': ar,
            'stage': _block_stage(plan, bid),
            'envelope': [round(x, 2) for x in r] if r else None,
            'nearestBlockGap': gm['nearestBlockGap'].get(bid),
        })
    out = {
        'schema': SCHEMA, 'ok': bool(ok), 'changed': False, 'status': 'ALREADY_COMPACT' if ok else 'SPREAD_TOO_LARGE',
        'thresholds': {'maxLayoutEnvelopeRatio': th['maxLayoutEnvelopeRatio'], 'maxBlockGap': th['maxBlockGap'],
                       'maxNearGap': th['maxNearGap'], 'minBlockGap': th['minBlockGap'],
                       'minPartGap': th['minPartGap'], 'grid': th['grid']},
        'blocks': blocks_report,
        'blockCount': len(blocks),
        'anchorBlock': (extra or {}).get('anchorBlock'),
        'anchorRef': (extra or {}).get('anchorRef'),
        'layoutEnvelope': [round(x, 2) for x in whole] if whole else None,
        'layoutEnvelopeArea': round(env_area, 1),
        'pageArea': round(page_area, 1),
        'envelopeRatio': round(ratio, 5) if ratio is not None else None,
        'layoutEnvelopeRatio': round(ratio, 5) if ratio is not None else None,
        'maxBlockGap': gm['maxBlockGap'],
        'maxBlockGapPair': gm['maxBlockGapPair'],
        'blockGaps': {k: v for k, v in gm['blockGaps'].items() if gm['nearestBlockGap'].get(k.split('|')[0], {}).get('block') == k.split('|')[1] or gm['nearestBlockGap'].get(k.split('|')[1], {}).get('block') == k.split('|')[0]},
        'nearestBlockGap': gm['nearestBlockGap'],
        'nearIntents': near,
        'nearIntentViolations': near_bad,
        'checks': {
            'bodyOverlap': not bo, 'bodyOverlaps': bo[:12],
            'labelOverlap': not lbl, 'outOfBounds': not oob, 'titleBlockKeepout': not title,
            'envelopeRatioOk': ratio is not None and ratio <= th['maxLayoutEnvelopeRatio'] + 1e-9,
            'maxBlockGapOk': gm['maxBlockGap'] <= th['maxBlockGap'] + 1e-9,
            'nearIntentOk': not near_bad,
            'validationIssues': len(issues), 'validationCodes': codes[:20],
        },
        'validationIssues': len(issues), 'validationCodes': codes[:20],
        'crossBlockWires': (extra or {}).get('crossBlockWires') or [],
        'failCodes': sorted(set(fail_codes)),
    }
    return out


def _stage_order(plan, blocks, attr, anchorBlock):
    """Return (order, orderSource): block ids in intended flow order; anchor first handled separately.

    Deterministic: explicit block-name / layoutIntent stage first, then connectivity hop distance
    from the anchor (network relation), then original block order.  If a block cannot be placed in
    ANY stage or connected to the anchor by shared nets -> orderSource['unknown'] lists it (caller
    may fail with BLOCK_COMPACT_FAILED, never random placement).
    """
    stages = {b: _block_stage(plan, b) for b in blocks}
    unknown_stage = [b for b in blocks if stages[b] is None]
    # net-sharing block graph
    net_blocks = {}
    tn = plan.get('targetNetlist') or {}
    pblk = (attr or {}).get('partBlock') or {}
    for ref in pblk:
        blk = pblk[ref]
        for pn in ((plan.get('pins') or {}).get(ref) or {}):
            net = tn.get('%s.%s' % (ref, pn))
            if net:
                net_blocks.setdefault(str(net), set()).add(blk)
    adj = {b: set() for b in blocks}
    for net, bs in net_blocks.items():
        for a in bs:
            adj[a] |= (bs - {a})
    # BFS hop distance from anchor
    hop = {anchorBlock: 0}
    q = [anchorBlock]
    while q:
        x = q.pop(0)
        for y in sorted(adj.get(x, ())):
            if y not in hop:
                hop[y] = hop[x] + 1
                q.append(y)
    sources = []
    order = []
    for b in sorted(blocks, key=lambda x: (stages[x] if stages[x] is not None else 99, blocks[x].get('_idx', 0), x)):
        if b == anchorBlock:
            continue
        if stages[b] is None and b not in hop:
            sources.append(b)
        order.append(b)
    return order, {'stages': stages, 'unknownStage': unknown_stage, 'unreachable': sources, 'hop': hop}


def _priority(plan, bid):
    gi = ((plan.get('layoutIntent') or {}).get('groups') or {}).get(bid) if isinstance(plan.get('layoutIntent'), dict) else None
    pr = (gi or {}).get('priority') if isinstance(gi, dict) else None
    return {'high': 0, 'medium': 1, 'low': 2}.get(pr, 1)


def _apply_shifts(plan, attr, groups, shift):
    newp = copy.deepcopy(plan)
    byref = {q['ref']: q for q in newp.get('parts', []) if isinstance(q, dict) and q.get('ref')}
    for bid, (dx, dy) in shift.items():
        if abs(dx) < 1e-9 and abs(dy) < 1e-9:
            continue
        g = groups[bid]
        for ref in g['parts']:
            q = byref.get(ref)
            if not q:
                continue
            q['x'] = round(q['x'] + dx, 6); q['y'] = round(q['y'] + dy, 6)
            for pn, xy in (newp.get('pins', {}).get(ref) or {}).items():
                newp['pins'][ref][pn] = [round(xy[0] + dx, 6), round(xy[1] + dy, 6)]
            bb = (newp.get('bodies') or {}).get(ref)
            if isinstance(bb, list) and len(bb) == 4:
                newp['bodies'][ref] = [round(bb[0] + dx, 6), round(bb[1] + dy, 6), round(bb[2] + dx, 6), round(bb[3] + dy, 6)]
        for wi in g['wires']:
            w = (newp.get('wires') or [])[wi]
            pts = w.get('pts') or []
            w['pts'] = [round(v + (dx if i % 2 == 0 else dy), 6) for i, v in enumerate(pts)]
        for fi in g['flags']:
            f = (newp.get('flags') or [])[fi]
            f['x'] = round(f['x'] + dx, 6); f['y'] = round(f['y'] + dy, 6)
    return newp


def _shift_one_part(plan, ref, fp, dx, dy):
    """Move one wire-less part and all pin-derived geometry; labels remain ref/pin based."""
    q = next((p for p in plan.get('parts') or [] if p.get('ref') == ref), None)
    if q is None:
        raise KeyError(ref)
    q['x'] = round(q['x'] + dx, 6)
    q['y'] = round(q['y'] + dy, 6)
    for pn, xy in (plan.get('pins', {}).get(ref) or {}).items():
        plan['pins'][ref][pn] = [round(xy[0] + dx, 6), round(xy[1] + dy, 6)]
    bb = (plan.get('bodies') or {}).get(ref)
    if isinstance(bb, list) and len(bb) == 4:
        plan['bodies'][ref] = [round(bb[0] + dx, 6), round(bb[1] + dy, 6),
                               round(bb[2] + dx, 6), round(bb[3] + dy, 6)]


def _compact_internal(plan, cfg, blocks):
    """Compact parts inside each functional block without changing the block anchor part.

    This repair is intentionally limited to plans with no wires and no flags.  In that case each
    part translation preserves connectivity because labels are generated from ref/pin geometry.
    Wired plans retain the conservative whole-block-only path and fail if an internal near intent
    cannot be proved after that move.
    """
    from . import autoplace as _ap
    th = thresholds(cfg)
    pb, keepouts, _c = frame.get_contract(plan)
    if pb is None:
        return None, {'errorCode': 'BLOCK_COMPACT_FAILED', 'blockedReason': 'BLOCK_COMPACT_FAILED: NO_VERIFIED_PAGE_BOUNDS'}
    newp = copy.deepcopy(plan)
    report = {'changed': False, 'mode': 'internal-part-compact', 'partShifts': {}, 'searchCandidates': 0}
    grid = max(1.0, th['grid'])
    li = newp.get('layoutIntent') if isinstance(newp.get('layoutIntent'), dict) else {}
    lip = li.get('parts') if isinstance(li.get('parts'), dict) else {}

    for bid, blk in blocks.items():
        refs = list(blk.get('refs') or [])
        if len(refs) < 2:
            continue
        fp = {r: _ap.footprint(newp, r) for r in refs}
        if any(fp[r] is None for r in refs):
            return None, dict(report, errorCode='BLOCK_COMPACT_FAILED',
                              blockedReason='BLOCK_COMPACT_FAILED: NO_PART_FOOTPRINT:%s' % bid)
        anchor = _anchor_ref(newp, refs)
        # High-priority and anchor-near parts are packed first; deterministic ref tie-break.
        def part_key(r):
            ent = lip.get(r) if isinstance(lip, dict) else {}
            near = (ent or {}).get('near', []) if isinstance(ent, dict) else []
            near_anchor = any(str(t).split('.', 1)[0] == anchor for t in near)
            return (0 if near_anchor else 1, _priority(newp, bid), -_part_pin_count(newp, r), r)
        order = [anchor] + sorted([r for r in refs if r != anchor], key=part_key)
        placed = {anchor: list(fp[anchor])}
        report['partShifts'][anchor] = {'block': bid, 'dx': 0.0, 'dy': 0.0}

        for ref in order[1:]:
            f0 = fp[ref]
            body0 = list(newp['bodies'][ref])
            w = f0[2] - f0[0]
            h = f0[3] - f0[1]
            xs = []
            x = math.ceil(pb[0] / grid) * grid
            while x + w <= pb[2] + 1e-9:
                xs.append(x)
                x += grid
            ys = []
            y = math.ceil(pb[1] / grid) * grid
            while y + h <= pb[3] + 1e-9:
                ys.append(y)
                y += grid
            cands = [(xx, yy) for yy in ys for xx in xs]
            if len(cands) > MAX_CANDIDATES_PER_PART:
                stride = max(1, math.ceil(len(cands) / MAX_CANDIDATES_PER_PART))
                cands = cands[::stride][:MAX_CANDIDATES_PER_PART]
            best = None
            ent = lip.get(ref) if isinstance(lip, dict) else {}
            near = (ent or {}).get('near', []) if isinstance(ent, dict) else []
            for xx, yy in cands:
                report['searchCandidates'] += 1
                cand = [xx, yy, xx + w, yy + h]
                if any(_ov(cand, k['rect']) for k in keepouts):
                    continue
                if any(_rect_gap(cand, other) < th['minPartGap'] - 1e-9 for other in placed.values()):
                    continue
                dx = xx - f0[0]
                dy = yy - f0[1]
                sb = [body0[0] + dx, body0[1] + dy, body0[2] + dx, body0[3] + dy]
                near_pen = 0.0
                feasible = True
                for target in near:
                    tref = str(target).split('.', 1)[0]
                    if tref not in placed:
                        continue  # cross-block target is enforced after block placement
                    gap = _near_gap(newp, ref, target, source_body=sb)
                    if gap is None or gap > th['maxNearGap'] + 1e-9:
                        feasible = False
                        break
                    near_pen += gap
                if not feasible:
                    continue
                allenv = list(placed.values()) + [cand]
                envb = [min(v[0] for v in allenv), min(v[1] for v in allenv),
                        max(v[2] for v in allenv), max(v[3] for v in allenv)]
                area = (envb[2] - envb[0]) * (envb[3] - envb[1])
                ac = placed[anchor]
                dist = math.hypot((cand[0] + cand[2] - ac[0] - ac[2]) / 2.0,
                                  (cand[1] + cand[3] - ac[1] - ac[3]) / 2.0)
                # Anchor proximity comes before raw bbox area: long label leads otherwise make
                # a horizontal parts train look smaller while leaving feedback parts far away.
                score = (round(dist, 1), round(area, 1), round(near_pen, 2), yy, xx)
                if best is None or score < best[0]:
                    best = (score, cand, dx, dy, sb)
            if best is None:
                return None, dict(report, errorCode='BLOCK_COMPACT_FAILED',
                                  blockedReason='BLOCK_COMPACT_FAILED: NO_FEASIBLE_INTERNAL_PLACEMENT:%s:%s' % (bid, ref))
            _score, cand, dx, dy, sb = best
            _shift_one_part(newp, ref, f0, dx, dy)
            placed[ref] = cand
            report['partShifts'][ref] = {
                'block': bid, 'dx': round(dx, 6), 'dy': round(dy, 6),
                'bodyBefore': [round(v, 3) for v in body0], 'bodyAfter': [round(v, 3) for v in sb],
            }
            if abs(dx) > 1e-9 or abs(dy) > 1e-9:
                report['changed'] = True
    return newp, report


def compact_plan(plan, cfg=None, attr=None, probs=None, quality_before=None, anchor=None):
    """Try to make `plan` functional-block compact.  Return (new_plan_or_None, report).

    The report is a layout-quality/1 object (before/after/envelopeRatio/maxBlockGap/blocks/shifts/
    crossBlockWires/checks).  Fail closed: CROSS_BLOCK_WIRE / BLOCK_COMPACT_FAILED /
    MAX_LAYOUT_SPREAD / PAGE_CAPACITY_EXCEEDED.
    """
    th = thresholds(cfg)
    original_plan = plan
    if attr is None or probs is None:
        attr, probs = compact.attribute(plan)
    before = quality_before or evaluate(plan, cfg, attr=attr, extra={})
    blocks = _block_groups(plan, attr)
    if not blocks:
        rep = dict(before); rep.update({'ok': False, 'status': 'BLOCKED', 'errorCode': 'BLOCK_COMPACT_FAILED',
                                        'blockedReason': 'BLOCK_COMPACT_FAILED: plan has no blocks for block-aware layout'})
        return None, rep
    probs = probs or []
    cross = [p for p in probs if p.get('code') == 'CROSS_BLOCK_WIRE']
    if cross:
        rep = dict(before); rep.update({'ok': False, 'status': 'BLOCKED', 'errorCode': 'CROSS_BLOCK_WIRE',
                                        'blockedReason': 'CROSS_BLOCK_WIRE: %d wire(s) touch pins of different blocks; rigid block move cannot preserve connectivity: %s' % (
                                            len(cross), json_short(cross[:8])),
                                        'crossBlockWires': cross[:50], 'attributionProblems': probs[:20]})
        return None, rep
    if probs:
        rep = dict(before); rep.update({'ok': False, 'status': 'BLOCKED', 'errorCode': 'BLOCK_COMPACT_FAILED',
                                        'blockedReason': 'BLOCK_COMPACT_FAILED: block attribution incomplete: %s' % json_short(probs[:8]),
                                        'attributionProblems': probs[:20]})
        return None, rep
    internal_report = {'changed': False, 'mode': 'not-needed-or-unsafe', 'partShifts': {}, 'searchCandidates': 0}
    if not plan.get('wires') and not plan.get('flags'):
        work, internal_report = _compact_internal(plan, cfg, blocks)
        if work is None:
            rep = dict(before)
            rep.update({'ok': False, 'status': 'BLOCKED',
                        'errorCode': internal_report.get('errorCode', 'BLOCK_COMPACT_FAILED'),
                        'blockedReason': internal_report.get('blockedReason', 'BLOCK_COMPACT_FAILED'),
                        'internalCompaction': internal_report})
            return None, rep
        plan = work
        attr, probs = compact.attribute(plan)
        if probs:
            rep = dict(before)
            rep.update({'ok': False, 'status': 'BLOCKED', 'errorCode': 'BLOCK_COMPACT_FAILED',
                        'blockedReason': 'BLOCK_COMPACT_FAILED: attribution changed during internal compaction',
                        'internalCompaction': internal_report})
            return None, rep
    groups = attr.get('blocks') or {}
    env = _envelopes(plan, attr, blocks)
    if any(v is None for v in env.values()):
        rep = dict(before); rep.update({'ok': False, 'status': 'BLOCKED', 'errorCode': 'BLOCK_COMPACT_FAILED',
                                        'blockedReason': 'BLOCK_COMPACT_FAILED: BLOCK_WITH_NO_GEOMETRY'})
        return None, rep
    # ---- anchor: block with a core IC (U*) / most pins; layoutIntent NOT trusted blindly for safety
    def anchor_key(b):
        refs = blocks[b]['refs']
        us = [r for r in refs if re.match(r'^U\d+$', r)]
        return (1 if us else 0, sum(_part_pin_count(plan, r) for r in us), _part_pin_count(plan, b and refs[0]) if refs else 0,
                len(refs), -list(blocks).index(b))
    anchorBlock = anchor if (anchor in blocks) else max(blocks, key=anchor_key)
    anchorRef = _anchor_ref(plan, blocks[anchorBlock]['refs'])
    for i, b in enumerate(blocks):
        blocks[b]['_idx'] = i
    order, oinf = _stage_order(plan, blocks, attr, anchorBlock)
    # Blocks that neither have a stage keyword nor share a net with anchor can't be ordered safely.
    if oinf['unreachable']:
        rep = dict(before); rep.update({'ok': False, 'status': 'BLOCKED', 'errorCode': 'BLOCK_COMPACT_FAILED',
                                        'blockedReason': 'BLOCK_COMPACT_FAILED: BLOCK_ORDER_UNKNOWN (no stage keyword and no net connection to anchor): %s' % ','.join(oinf['unreachable'])})
        return None, rep
    # ---- placement (greedy, bounded grid search):
    pb, keepouts, _c = frame.get_contract(plan)
    if pb is None:
        rep = dict(before); rep.update({'ok': False, 'status': 'BLOCKED', 'errorCode': 'BLOCK_COMPACT_FAILED',
                                        'blockedReason': 'BLOCK_COMPACT_FAILED: NO_VERIFIED_PAGE_BOUNDS'})
        return None, rep
    # expand: sort by stage, then priority, then connectivity hop (nearer anchor first), then size
    def place_key(b):
        st = oinf['stages'].get(b)
        return (st if st is not None else oinf['hop'].get(b, 99), _priority(plan, b), -len(blocks[b]['refs']), b)
    order = sorted(order, key=place_key)
    placed = {anchorBlock: list(env[anchorBlock])}
    shifts = {anchorBlock: (0.0, 0.0)}
    grid = max(1.0, th['grid'])
    # The anchor block is normally left where it is; but a scattered/out-of-bounds anchor must be
    # brought back into the measured safe area first (nearest legal grid position, deterministic).
    def _safe_rect(r):
        return (r[0] >= pb[0] - 1e-9 and r[1] >= pb[1] - 1e-9 and r[2] <= pb[2] + 1e-9 and r[3] <= pb[3] + 1e-9
                and not any(_ov(r, k['rect']) for k in keepouts))
    if not _safe_rect(placed[anchorBlock]):
        ar = env[anchorBlock]; aw = ar[2] - ar[0]; ah = ar[3] - ar[1]
        ac0 = ((ar[0] + ar[2]) / 2.0, (ar[1] + ar[3]) / 2.0)
        best0 = None
        ax = math.ceil(pb[0] / grid) * grid
        while ax + aw <= pb[2] + 1e-9:
            ay = math.ceil(pb[1] / grid) * grid
            while ay + ah <= pb[3] + 1e-9:
                c0 = [ax, ay, ax + aw, ay + ah]
                if _safe_rect(c0):
                    c1 = ((ax + ax + aw) / 2.0, (ay + ay + ah) / 2.0)
                    key0 = (round(math.hypot(c1[0] - ac0[0], c1[1] - ac0[1]), 1), ay, ax)
                    if best0 is None or key0 < best0[0]:
                        best0 = (key0, c0)
                ay += grid
            ax += grid
        if best0 is None:
            rep = dict(before); rep.update({'ok': False, 'status': 'BLOCKED', 'errorCode': 'BLOCK_COMPACT_FAILED',
                                            'blockedReason': 'BLOCK_COMPACT_FAILED: anchor block %s has no legal position' % anchorBlock})
            return None, rep
        placed[anchorBlock] = best0[1]
        shifts[anchorBlock] = (round(best0[1][0] - ar[0], 4), round(best0[1][1] - ar[1], 4))
    anchor_c = ((placed[anchorBlock][0] + placed[anchorBlock][2]) / 2.0,
                (placed[anchorBlock][1] + placed[anchorBlock][3]) / 2.0)
    # layoutIntent near targets (block-level)
    li = plan.get('layoutIntent') if isinstance(plan.get('layoutIntent'), dict) else {}
    lip = li.get('parts') if isinstance(li.get('parts'), dict) else {}
    partBlock = attr.get('partBlock') or {}
    near_blocks = {}
    for b in blocks:
        ts = set()
        for ref in blocks[b]['refs']:
            ent = lip.get(ref) if isinstance(lip, dict) else None
            for tok in (ent or {}).get('near', []) if isinstance(ent, dict) else []:
                tref = str(tok).split('.')[0]
                tb = partBlock.get(tref)
                if tb and tb != b:
                    ts.add(tb)
        near_blocks[b] = ts

    cand_limit = MAX_CANDIDATES_PER_BLOCK
    for b in order:
        r0 = env[b]
        w = r0[2] - r0[0]; h = r0[3] - r0[1]
        st = oinf['stages'].get(b)
        # candidate origins: grid positions in the measured safe area (bounded by MAX_CANDIDATES)
        xs = []
        x = math.ceil((pb[0] - r0[0]) / grid) * grid + r0[0]  # keep original fractional part alignment
        # simpler: iterate absolute grid origins
        x = math.ceil(pb[0] / grid) * grid
        while x + w <= pb[2] + 1e-9:
            xs.append(x); x += grid
        ys = []
        y = math.ceil(pb[1] / grid) * grid
        while y + h <= pb[3] + 1e-9:
            ys.append(y); y += grid
        # Sort candidates uniformly to make the cap deterministic; pref peripheral first later by score.
        cands = [(xx, yy) for yy in ys for xx in xs]
        if len(cands) > cand_limit:
            # deterministic thinning (keep the cap): uniform stride
            stride = max(1, math.ceil(len(cands) / cand_limit))
            cands = cands[::stride][:cand_limit]
        best = None
        tried = 0
        for xx, yy in cands:
            tried += 1
            if tried > cand_limit:
                break
            cand = [xx, yy, xx + w, yy + h]
            # page + keepouts
            if cand[0] < pb[0] - 1e-9 or cand[1] < pb[1] - 1e-9 or cand[2] > pb[2] + 1e-9 or cand[3] > pb[3] + 1e-9:
                continue
            if any(_ov(cand, k['rect']) for k in keepouts):
                continue
            ok2 = True
            for pb2, pr in placed.items():
                if _rect_gap(cand, pr) < th['minBlockGap'] - 1e-9:
                    ok2 = False; break
            if not ok2:
                continue
            # score
            allenv = list(placed.values()) + [cand]
            envb = [min(v[0] for v in allenv), min(v[1] for v in allenv), max(v[2] for v in allenv), max(v[3] for v in allenv)]
            area = (envb[2] - envb[0]) * (envb[3] - envb[1])
            cxc = (cand[0] + cand[2]) / 2.0; cyc = (cand[1] + cand[3]) / 2.0
            # flow direction penalty: input left, output/indicator right, feedback below anchor
            flow_pen = 0.0
            if st == 0:
                flow_pen += max(0.0, cxc - anchor_c[0])
            elif st in (3, 4):
                flow_pen += max(0.0, anchor_c[0] - cxc)
            elif st == 2:
                flow_pen += max(0.0, cyc - anchor_c[1])
            # Hard per-part near constraints across already placed blocks.  A block-envelope
            # score alone can leave R1/R2 hundreds of units away from U1 while looking "compact".
            near_pen = 0.0
            for ref in blocks[b]['refs']:
                ent = lip.get(ref) if isinstance(lip, dict) else {}
                for target in (ent or {}).get('near', []) if isinstance(ent, dict) else []:
                    tref = str(target).split('.', 1)[0]
                    tb = partBlock.get(tref)
                    if tb not in placed:
                        continue
                    dx0 = xx - r0[0]
                    dy0 = yy - r0[1]
                    sb0 = plan['bodies'][ref]
                    sb = [sb0[0] + dx0, sb0[1] + dy0, sb0[2] + dx0, sb0[3] + dy0]
                    tdx, tdy = shifts.get(tb, (0.0, 0.0))
                    if str(target) in plan.get('bodies', {}):
                        tb0 = plan['bodies'][str(target)]
                        tr = [tb0[0] + tdx, tb0[1] + tdy, tb0[2] + tdx, tb0[3] + tdy]
                        ng = _euclid_rect_gap(sb, tr)
                    elif '.' in str(target):
                        _tr, _tp = str(target).split('.', 1)
                        xy = (plan.get('pins', {}).get(_tr) or {}).get(_tp)
                        ng = _point_rect_gap((xy[0] + tdx, xy[1] + tdy), sb) if xy else None
                    else:
                        ng = None
                    if ng is None or ng > th['maxNearGap'] + 1e-9:
                        ok2 = False
                        break
                    near_pen += ng
                if not ok2:
                    break
            if not ok2:
                continue
            score = (round(area, 1), round(flow_pen + near_pen * 0.5, 2), round(math.hypot(cxc - anchor_c[0], cyc - anchor_c[1]), 1), yy, xx)
            if best is None or score < best[0]:
                best = (score, cand)
        if best is None:
            rep = dict(before); rep.update({'ok': False, 'status': 'BLOCKED', 'errorCode': 'BLOCK_COMPACT_FAILED',
                                            'blockedReason': 'BLOCK_COMPACT_FAILED: NO_FEASIBLE_PLACEMENT_FOR_BLOCK:%s' % b,
                                            'placedSoFar': {k: [round(v, 2) for v in vv] for k, vv in placed.items()}})
            return None, rep
        cand = best[1]
        placed[b] = cand
        shifts[b] = (round(cand[0] - r0[0], 4), round(cand[1] - r0[1], 4))

    newp = _apply_shifts(plan, attr, groups, shifts)
    newp.setdefault('meta', {})['planHash'] = plancheck.plan_hash(newp)
    newp['meta']['autoplace'] = {
        'schema': 'autoplace-evidence/1', 'status': 'PLACED', 'mode': 'block-compact',
        'gap': th['minPartGap'], 'margin': 0.0, 'rowGap': th['minBlockGap'], 'grid': grid,
        'maxRowWidth': None,
        'anchorBlock': anchorBlock, 'anchorRef': anchorRef,
        'layoutQuality': {'schema': SCHEMA, 'thresholds': th},
    }
    after = evaluate(newp, cfg, extra={'anchorBlock': anchorBlock, 'anchorRef': anchorRef})
    # re-evaluate attr for cross wires count (should be none since probs empty)
    rep = dict(after)
    rep.update({
        'schema': SCHEMA, 'changed': True, 'status': 'PLACED', 'ok': bool(after['ok']),
        'anchorBlock': anchorBlock, 'anchorRef': anchorRef,
        'blockOrder': [anchorBlock] + order,
        'blockShifts': {b: {'dx': shifts[b][0], 'dy': shifts[b][1],
                            'before': [round(v, 2) for v in env[b]],
                            'after': [round(v, 2) for v in placed[b]]} for b in blocks},
        'before': before, 'after': after,
        'internalCompaction': internal_report,
        'planHashBefore': original_plan.get('meta', {}).get('planHash'), 'planHashAfter': newp['meta']['planHash'],
        'planHashRecomputed': newp['meta']['planHash'] == plancheck.plan_hash(newp),
        'netlistUnchanged': original_plan.get('targetNetlist') == newp.get('targetNetlist'),
        'wireTotalLengthBefore': round(compact._wire_len(original_plan), 3), 'wireTotalLengthAfter': round(compact._wire_len(newp), 3),
    })
    if not after['ok']:
        rep['ok'] = False
        rep['status'] = 'BLOCKED'
        rep['errorCode'] = 'MAX_LAYOUT_SPREAD'
        rep['blockedReason'] = 'MAX_LAYOUT_SPREAD: after block compaction thresholds still exceeded: %s' % json_short(after.get('failCodes') or [])
        return None, rep
    # a successful compact MUST be valid / netlist preserved / rigid translation only
    if list(after.get('validationCodes') or []):
        rep['ok'] = False; rep['status'] = 'BLOCKED'; rep['errorCode'] = 'BLOCK_COMPACT_FAILED'
        rep['blockedReason'] = 'BLOCK_COMPACT_FAILED: validation after compact: %s' % after.get('validationCodes')
        return None, rep
    if not rep['netlistUnchanged']:
        rep['ok'] = False; rep['status'] = 'BLOCKED'; rep['errorCode'] = 'BLOCK_COMPACT_FAILED'
        rep['blockedReason'] = 'BLOCK_COMPACT_FAILED: targetNetlist changed'
        return None, rep
    return newp, rep


def json_short(x):
    import json
    try:
        return json.dumps(x, ensure_ascii=False)[:400]
    except Exception:
        return str(x)[:400]


def prepare(plan, cfg=None):
    """Default gate: return (effective_plan_or_None, layout-quality report).

    * already within thresholds -> (plan, report with changed=False) — no move, no hash change;
    * otherwise compact via block-rigid translations; over-threshold remains -> None, MAX_LAYOUT_SPREAD;
    * unsafe / impossible -> None, CROSS_BLOCK_WIRE or BLOCK_COMPACT_FAILED.
    """
    attr, probs = compact.attribute(plan)
    # cross-block wires do not affect the metric; the quality pass can still succeed without moving.
    issues = plancheck.validate_plan(plan)[0]
    if issues:
        # Only layout-class problems (out-of-bounds / keepout / overlap) may be repaired by moving
        # blocks.  Any other validation defect is left for run_eda to report as PLAN_INVALID.
        _codes = [str(i.get('code', '')) for i in issues]
        if not all(('OUT_OF_BOUNDS' in c or 'KEEPOUT' in c or 'OVERLAP' in c) for c in _codes):
            return plan, None
        # An already-wired plan that is INVALID is a broken authoring attempt: do not silently
        # re-layout it.  Let validate fail it as PLAN_INVALID with 0 EDA invokes (old hard gate).
        # Valid wired plans below are still compacted (Task E: no more "wires -> skip").
        if plan.get('wires'):
            return plan, None
    q = evaluate(plan, cfg, attr=attr, issues=issues, extra={'crossBlockWires': [p for p in probs if p.get('code') == 'CROSS_BLOCK_WIRE']})
    if q['ok']:
        return plan, q
    np, rep = compact_plan(plan, cfg, attr=attr, probs=probs, quality_before=q,
                           anchor=(cfg or {}).get('layoutAnchorBlock'))
    if np is None:
        # Last-resort legacy fallback (only when the block-rigid move cannot repair a plan that is
        # already geometrically torn internally, e.g. every part was flattened onto one line by an
        # LLM).  Shelf placement is allowed ONLY if the resulting plan passes the same layout
        # quality thresholds; otherwise keep the fail-closed block error.
        if rep.get('errorCode') != 'CROSS_BLOCK_WIRE':
            try:
                from . import autoplace as _ap
                np2, rep2 = _ap.autoplace(
                    plan, gap=float(cfg.get('autoPlaceGap', 30.0)),
                    margin=float(cfg.get('autoPlaceMargin', 12.0)),
                    max_row_width=float(cfg.get('autoPlaceMaxRowWidth', 900.0)))
            except Exception:
                np2, rep2 = None, None
            if np2 is not None and not plancheck.validate_plan(np2)[0]:
                q2 = evaluate(np2, cfg)
                if q2['ok']:
                    rep2 = dict(rep2)
                    rep2['layoutQuality'] = q2
                    rep2['schema'] = SCHEMA
                    rep2['mode'] = 'legacy-shelf-fallback'
                    rep2['before'] = q
                    rep2['after'] = q2
                    rep2['envelopeRatio'] = q2['envelopeRatio']
                    rep2['maxBlockGap'] = q2['maxBlockGap']
                    rep2['ok'] = True
                    rep2['changed'] = True
                    return np2, rep2
        return None, rep
    return np, rep
