# -*- coding: utf-8 -*-
"""autoplace.py — deterministic pre-routing placement inside the measured safe area (v3.7).

Parts are packed as whole footprints (body + pins + label leads + label text boxes + flags) in
shelf rows inside pageBounds, with keepouts (measured title block) expanded by a margin.  Gap
between any two footprints >= `gap`.  Never places a part outside the safe area or on the title
block.  Wires are NOT moved: autoplace must be run before routing (wires present -> BLOCKED).
"""
import copy
import math

from . import frame, textmodel, plancheck


def footprint(plan, ref):
    """BBox of everything that belongs to a part: body + pin bars + label leads + label text + flag boxes."""
    rects = []
    b = (plan.get('bodies') or {}).get(ref)
    if isinstance(b, list) and len(b) == 4:
        rects.append(list(b))
    pins = (plan.get('pins') or {}).get(ref) or {}
    pr = plan.get('pinRot') or {}
    for pn, xy in pins.items():
        rot = pr.get('%s.%s' % (ref, pn), 0)
        rects.append(frame.pin_rect(xy, rot))
    # v3.23: wires attached to this part's pins are part of its footprint (their length counts!)
    _xw = []
    for _wi, _w in enumerate(plan.get('wires') or []):
        _pts = _w.get('pts') or []
        if len(_pts) < 4:
            continue
        _ends = [(float(_pts[0]), float(_pts[1])), (float(_pts[-2]), float(_pts[-1]))]
        _mine = False
        for _e in _ends:
            for _pn, _xy in pins.items():
                if abs(_xy[0] - _e[0]) <= 0.6 and abs(_xy[1] - _e[1]) <= 0.6:
                    _mine = True
        if _mine:
            _xs = [float(v) for v in _pts[0::2]]; _ys = [float(v) for v in _pts[1::2]]
            rects.append([min(_xs), min(_ys), max(_xs), max(_ys)])
            _xw.append(_wi)
    labs = [(i, l) for i, l in enumerate(plan.get('labels') or []) if l.get('ref') == ref]
    for i, l in labs:
        xy = pins.get(l.get('pin'))
        if not xy:
            continue
        a, c = frame.label_lead((xy[0], xy[1]), pr.get('%s.%s' % (ref, l.get('pin')), 0))
        rects.append([min(a[0], c[0]), min(a[1], c[1]), max(a[0], c[0]), max(a[1], c[1])])
        box, _ = textmodel.label_text_box(plan, l)
        if box:
            rects.append(list(box))
    if not rects:
        return None
    return [min(r[0] for r in rects), min(r[1] for r in rects), max(r[2] for r in rects), max(r[3] for r in rects)]


def autoplace(plan, gap=36.0, margin=14.4, row_gap=None, grid=5.0, max_row_width=900.0, move_wires=False):
    """Return (new_plan_or_None, report)."""
    pb, keepouts, cissues = frame.get_contract(plan)
    rep = {'schema': 'autoplace-report/1', 'ok': False, 'status': 'BLOCKED', 'gap': gap, 'margin': margin,
           'maxRowWidth': max_row_width}
    if pb is None or cissues:
        rep['blockedReason'] = 'NO_VERIFIED_PAGE_BOUNDS'
        return None, rep
    _wire_owner = {}
    if plan.get('wires'):
        if not move_wires:
            rep['blockedReason'] = 'WIRES_PRESENT: autoplace must run before routing (wires are not moved); pass move_wires=True to move part-attached wires too'
            return None, rep
        # v3.23: a wire can be moved with ONE part only if both its endpoints are free/touch that part's pins.
        # Build wire -> owner part map; a wire touching pins of 2 different parts is blocked.
        _pins = plan.get('pins') or {}
        for _wi, _w in enumerate(plan.get('wires') or []):
            _pts = _w.get('pts') or []
            if len(_pts) < 4:
                continue
            _refs = set()
            for _j in range(0, len(_pts) - 3, 2):
                for _ref, _pm in _pins.items():
                    for _pn, _xy in _pm.items():
                        if abs(_xy[0] - _pts[_j]) <= 0.6 and abs(_xy[1] - _pts[_j + 1]) <= 0.6:
                            _refs.add(_ref)
            if len(_refs) == 1:
                _wire_owner[_wi] = next(iter(_refs))
            elif len(_refs) > 1:
                rep['blockedReason'] = 'WIRE_BRIDGES_MULTIPLE_PARTS: wire w%d touches pins of %s (manual routing needed)' % (_wi, sorted(_refs))
                return None, rep
            # _refs == empty: dangling/rail wire -> not owned; left untouched (may then report collision)
    gap = float(gap); margin = float(margin); row_gap = float(row_gap if row_gap is not None else gap)
    fp = {}
    for q in plan.get('parts', []):
        ref = q['ref']
        b = footprint(plan, ref)
        if b is None:
            rep['blockedReason'] = 'NO_FOOTPRINT:%s' % ref
            return None, rep
        fp[ref] = b
    # expanded keepout rectangles (margin around them)
    kos = [[k['rect'][0] - margin, k['rect'][1] - margin, k['rect'][2] + margin, k['rect'][3] + margin] for k in keepouts]
    # usable rows: the strip above the first keepout (title block in the lower right) and, optionally,
    # the left column beside it.
    # v3.15: EDA API y grows UP.  The title block keepout sits at the BOTTOM-right (low y, high x).
    #  region 'above' : full width, y from the keepout's TOP edge to the page top
    #  region 'left'  : left of the keepout, y from the page bottom up to the keepout's top edge (packed first
    #                   only if 'above' is too small)
    ko_top = max([k[3] for k in kos], default=pb[1])
    left_w = min([k[0] for k in kos], default=pb[0])
    strip_top = [pb[0] + margin, max(pb[1] + margin, ko_top), pb[2] - margin, pb[3] - margin]
    strip_left = [pb[0] + margin, pb[1] + margin, min(pb[2], left_w), max(pb[1] + margin, ko_top)]
    regions = []
    if strip_top[3] - strip_top[1] > 10:
        regions.append(('above', strip_top))
    if strip_left[2] - strip_left[0] > 10 and strip_left[3] - strip_left[1] > 10:
        regions.append(('left', strip_left))
    order = [q['ref'] for q in plan.get('parts', [])]
    grid = float(grid or 0)
    _by = {q['ref']: q for q in plan.get('parts', [])}
    def _snap(v, base):
        # snap so that the part CENTRE lands on a multiple of grid (EDA DRC NETOBJECTONGRID)
        if grid <= 0:
            return v
        return base + (math.ceil((v - base) / grid - 1e-9) * grid)
    placed = {}  # ref -> new bbox
    jobs = []
    for regname, reg in regions:
        curx, cury, rowh = reg[0], reg[1], 0.0
        row_right = reg[0] + min(reg[2] - reg[0], float(max_row_width)) if max_row_width else reg[2]
        for ref in order:
            if ref in placed:
                continue
            b = fp[ref]
            w = b[2] - b[0]; h = b[3] - b[1]
            if w > row_right - reg[0] or h > reg[3] - reg[1]:
                continue  # try in next region
            qq = _by[ref]
            dx0 = fp[ref][0] - qq['x']; dy0 = fp[ref][1] - qq['y']
            sx = dx0 + math.ceil((curx - dx0) / grid - 1e-9) * grid
            sy = dy0 + math.ceil((cury - dy0) / grid - 1e-9) * grid
            if sx + w > row_right + 1e-9:
                curx = reg[0]; cury += rowh + row_gap + grid; rowh = 0.0
                sx = dx0 + math.ceil((curx - dx0) / grid - 1e-9) * grid
                sy = dy0 + math.ceil((cury - dy0) / grid - 1e-9) * grid
            if sy + h > reg[3] + 1e-9:
                break
            placed[ref] = [sx, sy, sx + w, sy + h]
            jobs.append((ref, regname, sx, sy))
            curx = sx + w + gap + grid
            rowh = max(rowh, h)
    missing = [r for r in order if r not in placed]
    if missing:
        rep['errorCode'] = 'PAGE_CAPACITY_EXCEEDED'
        rep['blockedReason'] = 'PAGE_CAPACITY_EXCEEDED: NO_ROOM_FOR: %s' % ','.join(missing[:12])
        rep['regions'] = regions
        return None, rep
    newp = copy.deepcopy(plan)
    byref = {q['ref']: q for q in newp['parts']}
    shifts = {}
    for ref, regname, X, Y in jobs:
        q = byref[ref]; old = fp[ref]
        dx = round(X - old[0], 6); dy = round(Y - old[1], 6)
        shifts[ref] = (dx, dy)
        q['x'] = round(q['x'] + dx, 6); q['y'] = round(q['y'] + dy, 6)
        for pn, xy in newp['pins'][ref].items():
            newp['pins'][ref][pn] = [round(xy[0] + dx, 6), round(xy[1] + dy, 6)]
        for _wi, _own in _wire_owner.items():
            if _own == ref:
                _ww = newp['wires'][_wi]
                _pts2 = _ww['pts']
                for _j in range(0, len(_pts2), 2):
                    _pts2[_j] = round(_pts2[_j] + dx, 6); _pts2[_j + 1] = round(_pts2[_j + 1] + dy, 6)
        bb = newp['bodies'][ref]
        newp['bodies'][ref] = [round(bb[0] + dx, 6), round(bb[1] + dy, 6), round(bb[2] + dx, 6), round(bb[3] + dy, 6)]
    newp.setdefault('meta', {})['autoplace'] = {
        'schema': 'autoplace-evidence/1', 'status': 'PLACED',
        'gap': gap, 'margin': margin, 'rowGap': row_gap, 'grid': grid,
        'maxRowWidth': max_row_width, 'regions': {n: r for n, r in regions}}
    newp.setdefault('meta', {})['planHash'] = plancheck.plan_hash(newp)
    iss, _ = plancheck.validate_plan(newp)
    rep.update({'ok': not iss, 'status': 'PLACED' if not iss else 'BLOCKED',
                'planHashBefore': plan.get('meta', {}).get('planHash'), 'planHashAfter': newp['meta']['planHash'],
                'placements': {r: {'region': rg, 'bbox': [round(v, 1) for v in placed[r]], 'dx': shifts[r][0], 'dy': shifts[r][1]} for r, rg, _x, _y in jobs},
                'regions': {n: r for n, r in regions}, 'keepoutsExpanded': kos,
                'validationIssues': len(iss), 'codes': sorted(set(i['code'] for i in iss))[:10]})
    if iss:
        rep['blockedReason'] = 'VALIDATION_FAILED_AFTER_PLACE: %s' % rep['codes']
        return None, rep
    return newp, rep
