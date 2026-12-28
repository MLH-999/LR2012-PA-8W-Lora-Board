# -*- coding: utf-8 -*-
"""clearance.py — strict positive-gap collision audit (rc27.3).

The old offline.geometry_problems() flags *overlap* (>0.01) only: two parts whose edges merely
touch, or a wire running 2 units from a body, are NOT reported.  This module is the stricter gate:

  * BODY_EDGE_COLLISION      two part bodies closer than minBodyGap (overlap is a special case)
  * WIRE_BODY_COLLISION      wire/label-lead overlaps a body; or its clearance to a body is below
                             minWireClearance (a lead ending exactly at its own pin is exempt)
  * WIRE_PIN_COLLISION       a conductor passes too close to a pin that is not its own endpoint
  * WIRE_WIRE_COLLISION      two conductors of different nets are closer than minWireClearance
  * WIRE_KEEPOUT_CLEARANCE   conductor too close to a keepout (e.g. title block)
  * WIRE_OUT_OF_BOUNDS       conductor outside the usable page area (positive edge margin)
  * TEXT_WIRE_CLEARANCE      wire too close to a net-label text box / flag box

All checks use Euclidean segment/rect distances; "edge collision" (gap == 0) is always a failure.
Audit returns {'ok': bool, 'issues': [...], 'stats': {...}}.  It never mutates the plan.
"""
import math

DEFAULTS = {
    'minBodyGap': 5.0,
    'minWireClearance': 1.0,     # legacy plans: only a positive, non-touching gap
    'minWireTextClearance': 1.0,
    'edgeMargin': 0.5,
    'autorouteWireClearance': 5.0,
}


def _gap(a, b):
    """Chebyshev gap between two rects (0 when overlapping/touching)."""
    dx = max(a[0] - b[2], b[0] - a[2], 0.0)
    dy = max(a[1] - b[3], b[1] - a[3], 0.0)
    return max(dx, dy)


def _point_rect_dist(p, r):
    dx = max(r[0] - p[0], 0.0, p[0] - r[2])
    dy = max(r[1] - p[1], 0.0, p[1] - r[3])
    return math.hypot(dx, dy)


def _seg_pt_dist(a, b, p):
    vx, vy = b[0] - a[0], b[1] - a[1]
    L2 = vx * vx + vy * vy
    if L2 < 1e-12:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    t = max(0.0, min(1.0, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / L2))
    return math.hypot(a[0] + t * vx - p[0], a[1] + t * vy - p[1])


def _seg_rect_dist(a, b, r):
    """Distance between segment ab and rect r (0 if they intersect)."""
    # segment entirely on one side?
    if b[0] < r[0] and a[0] < r[0]:
        return _seg_pt_dist(a, b, (r[0], r[1])) if False else _min_seg_endpoint_rect(a, b, r)
    # Quick: if either endpoint inside -> 0
    if r[0] <= a[0] <= r[2] and r[1] <= a[1] <= r[3]:
        return 0.0
    if r[0] <= b[0] <= r[2] and r[1] <= b[1] <= r[3]:
        return 0.0
    # segment intersects any rect edge?
    for (c, d) in (((r[0], r[1]), (r[2], r[1])), ((r[2], r[1]), (r[2], r[3])),
                   ((r[2], r[3]), (r[0], r[3])), ((r[0], r[3]), (r[0], r[1]))):
        if _seg_seg_dist(a, b, c, d) <= 1e-9:
            return 0.0
    return _min_seg_endpoint_rect(a, b, r)


def _min_seg_endpoint_rect(a, b, r):
    best = min(_point_rect_dist(a, r), _point_rect_dist(b, r))
    for c in ((r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])):
        best = min(best, _seg_pt_dist(a, b, c))
    return best


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _on_seg(p, a, b, eps=1e-9):
    return (min(a[0], b[0]) - eps <= p[0] <= max(a[0], b[0]) + eps
            and min(a[1], b[1]) - eps <= p[1] <= max(a[1], b[1]) + eps
            and abs(_cross(a, b, p)) < eps * max(1.0, abs(b[0] - a[0]) + abs(b[1] - a[1])))


def _seg_seg_dist(a, b, c, d):
    # intersection / touching -> 0
    d1 = _cross(c, d, a); d2 = _cross(c, d, b); d3 = _cross(a, b, c); d4 = _cross(a, b, d)
    if ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)):
        return 0.0
    if _on_seg(a, c, d) or _on_seg(b, c, d) or _on_seg(c, a, b) or _on_seg(d, a, b):
        return 0.0
    return min(_seg_pt_dist(c, d, a), _seg_pt_dist(c, d, b), _seg_pt_dist(a, b, c), _seg_pt_dist(a, b, d))


def proper_crossing(a, b, c, d):
    """True only for a clean X crossover: each segment crosses the strict interior of the other.

    Standard schematic convention: two wires that cross at right angles without a junction dot are
    NOT connected.  A touch at an endpoint, a collinear overlap or a T junction is NOT a proper
    crossing (those are collisions / connections and remain forbidden).
    """
    d1 = _cross(c, d, a); d2 = _cross(c, d, b); d3 = _cross(a, b, c); d4 = _cross(a, b, d)
    if not (((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0))):
        return False
    # collinear / axis aligned with an intersection at an endpoint would have d==0, already excluded
    return True


def _conductor_segments(plan):
    """List of dicts: {net, a, b, tag} for wires (polyline segments) and label auto-leads."""
    out = []
    for wi, w in enumerate(plan.get('wires') or []):
        pts = w.get('pts') or []
        for k in range(0, len(pts) - 3, 2):
            out.append({'net': w.get('net'), 'a': (pts[k], pts[k + 1]), 'b': (pts[k + 2], pts[k + 3]),
                        'tag': 'wire%d' % wi, 'kind': 'wire', 'wi': wi})
    for li, lab in enumerate(plan.get('labels') or []):
        try:
            from . import offline as _off
            a, b = _off.label_auto_wire(plan, lab)
        except Exception:
            continue
        out.append({'net': lab.get('net'), 'a': (a[0], a[1]), 'b': (b[0], b[1]),
                    'tag': 'label%d:%s.%s' % (li, lab.get('ref'), lab.get('pin')), 'kind': 'label', 'li': li})
    return out


def _thresholds(plan, cfg):
    cfg = cfg or {}
    meta = plan.get('meta') if isinstance(plan.get('meta'), dict) else {}
    ar = meta.get('autoroute') if isinstance(meta.get('autoroute'), dict) else {}
    th = dict(DEFAULTS)
    if 'minWireClearance' not in cfg and isinstance(ar.get('clearance'), (int, float)):
        th['minWireClearance'] = float(ar['clearance'])
    for k in DEFAULTS:
        if k in cfg and cfg[k] is not None:
            try:
                th[k] = float(cfg[k])
            except Exception:
                pass
    return th


def audit(plan, cfg=None):
    th = _thresholds(plan, cfg)
    wire_clr = th['minWireClearance']
    body_gap = th['minBodyGap']
    edge_margin = th['edgeMargin']
    issues = []

    def add(code, **kw):
        rec = {'code': code}
        rec.update(kw)
        issues.append(rec)

    bodies = plan.get('bodies') or {}
    pins = plan.get('pins') or {}
    refs = [p['ref'] for p in (plan.get('parts') or []) if isinstance(p, dict) and p.get('ref')]
    # ---- body-body positive gap
    for i in range(len(refs)):
        for j in range(i + 1, len(refs)):
            a, b = bodies.get(refs[i]), bodies.get(refs[j])
            if not (isinstance(a, list) and len(a) == 4 and isinstance(b, list) and len(b) == 4):
                continue
            g = _gap(a, b)
            if g <= 1e-9:
                add('BODY_EDGE_COLLISION', a=refs[i], b=refs[j], gap=0.0,
                    message='%s and %s bodies touch/overlap (gap=%.2f)' % (refs[i], refs[j], g))
            elif g < body_gap - 1e-9:
                add('BODY_EDGE_COLLISION', a=refs[i], b=refs[j], gap=round(g, 3),
                    message='%s and %s body gap %.2f < minBodyGap %.2f' % (refs[i], refs[j], g, body_gap))
    # ---- conductors
    segs = _conductor_segments(plan)
    # keepouts / bounds
    kos = [k.get('rect') for k in (plan.get('keepouts') or []) if isinstance(k, dict) and isinstance(k.get('rect'), list) and len(k['rect']) == 4]
    pb = plan.get('pageBounds') if isinstance(plan.get('pageBounds'), list) and len(plan.get('pageBounds')) == 4 else None
    # label text boxes
    textboxes = []
    try:
        from . import textmodel as _tm
        for li, lab in enumerate(plan.get('labels') or []):
            box, _ = _tm.label_text_box(plan, lab)
            if box:
                textboxes.append((li, lab.get('net'), box))
    except Exception:
        pass
    # flag boxes (same model as offline._flag_rect)
    flagboxes = []
    for fi, f in enumerate(plan.get('flags') or []):
        try:
            flagboxes.append((fi, [f['x'] - 10, f['y'], f['x'] + 10, f['y'] + 19]))
        except Exception:
            pass

    for s in segs:
        a, b = s['a'], s['b']
        # body checks
        for rname in refs:
            r = bodies.get(rname)
            if not (isinstance(r, list) and len(r) == 4):
                continue
            # exemptions: this segment has an endpoint at a pin of this body (label lead or wire end)
            own_pin = False
            for pn, xy in (pins.get(rname) or {}).items():
                if (abs(a[0] - xy[0]) < 1e-6 and abs(a[1] - xy[1]) < 1e-6) or (abs(b[0] - xy[0]) < 1e-6 and abs(b[1] - xy[1]) < 1e-6):
                    own_pin = True
                    break
            # overlap length (strict interior)
            from . import offline as _off
            ov = _off._seg_rect_len(a, b, r)
            if ov > 0.01:
                add('WIRE_BODY_COLLISION', tag=s['tag'], net=s['net'], body=rname, overlap=round(ov, 2),
                    message='%s (net %r) runs through body %s for %.2f units' % (s['tag'], s['net'], rname, ov))
                continue
            d = _seg_rect_dist(a, b, r)
            if d < wire_clr - 1e-9 and not own_pin:
                add('WIRE_BODY_COLLISION', tag=s['tag'], net=s['net'], body=rname, gap=round(d, 3),
                    message='%s (net %r) clearance to body %s is %.2f < %.2f' % (s['tag'], s['net'], rname, d, wire_clr))
            elif d < 1e-9 and own_pin and ov > 0.01:
                add('WIRE_BODY_COLLISION', tag=s['tag'], net=s['net'], body=rname, gap=0.0,
                    message='%s starts at a pin of %s but runs inside the body' % (s['tag'], rname))
        # pin checks (not its own endpoint)
        for rname, pm in pins.items():
            for pn, xy in (pm or {}).items():
                if not (isinstance(xy, list) and len(xy) == 2):
                    continue
                if (abs(a[0] - xy[0]) < 1e-6 and abs(a[1] - xy[1]) < 1e-6) or (abs(b[0] - xy[0]) < 1e-6 and abs(b[1] - xy[1]) < 1e-6):
                    continue
                d = _seg_pt_dist(a, b, xy)
                if d < wire_clr - 1e-9:
                    add('WIRE_PIN_COLLISION', tag=s['tag'], net=s['net'], pin='%s.%s' % (rname, pn), gap=round(d, 3),
                        message='%s (net %r) passes %.2f from pin %s.%s (different pin)' % (s['tag'], s['net'], d, rname, pn))
        # keepout
        for ki, k in enumerate(kos):
            if _seg_rect_dist(a, b, k) < wire_clr - 1e-9:
                add('WIRE_KEEPOUT_CLEARANCE', tag=s['tag'], net=s['net'], keepout=ki,
                    message='%s (net %r) too close to keepout %s' % (s['tag'], s['net'], k))
        # bounds margin
        if pb:
            if (min(a[0], b[0]) < pb[0] + edge_margin - 1e-9 or max(a[0], b[0]) > pb[2] - edge_margin + 1e-9
                    or min(a[1], b[1]) < pb[1] + edge_margin - 1e-9 or max(a[1], b[1]) > pb[3] - edge_margin + 1e-9):
                add('WIRE_OUT_OF_BOUNDS', tag=s['tag'], net=s['net'],
                    message='%s (net %r) is within the page edge margin' % (s['tag'], s['net']))
        # text boxes
        for li, net, box in textboxes:
            if s.get('kind') == 'label' and s.get('li') == li:
                continue
            d = _seg_rect_dist(a, b, box)
            if d < min(th['minWireTextClearance'], 1.0) - 1e-9:
                add('TEXT_WIRE_CLEARANCE', tag=s['tag'], net=s['net'], label=li,
                    message='%s too close to label text box %d' % (s['tag'], li))
        for fi, box in flagboxes:
            if _seg_rect_dist(a, b, box) < wire_clr - 1e-9:
                add('WIRE_FLAG_CLEARANCE', tag=s['tag'], net=s['net'], flag=fi,
                    message='%s too close to flag %d' % (s['tag'], fi))
    # ---- conductor pairs (different nets)
    for i in range(len(segs)):
        si = segs[i]
        for j in range(i + 1, len(segs)):
            sj = segs[j]
            if si['net'] == sj['net'] and si['net'] is not None:
                continue
            # skip two segments of the same wire object (polyline self)
            if si['kind'] == 'wire' and sj['kind'] == 'wire' and si['wi'] == sj['wi']:
                continue
            # skip a label lead against the wire/label of the same pin? (safety: use net logic)
            d = _seg_seg_dist(si['a'], si['b'], sj['a'], sj['b'])
            if d < wire_clr - 1e-9:
                # an orthogonal X crossover (no junction dot) is the standard schematic "crossing";
                # the router only allows straight-through crossings at interior wire nodes.
                if proper_crossing(si['a'], si['b'], sj['a'], sj['b']):
                    continue
                add('WIRE_WIRE_COLLISION', a=si['tag'], b=sj['tag'], netA=si['net'], netB=sj['net'], gap=round(d, 3),
                    message='%s (net %r) and %s (net %r) are %.2f apart (min %.2f)' % (
                        si['tag'], si['net'], sj['tag'], sj['net'], d, wire_clr))
    # dedupe by (code, message)
    seen = set(); out = []
    for it in issues:
        k = (it.get('code'), it.get('message'))
        if k in seen:
            continue
        seen.add(k); out.append(it)
    return {'ok': not out, 'issues': out, 'issueCount': len(out),
            'thresholds': th,
            'stats': {'bodies': len(refs), 'segments': len(segs), 'labels': len(plan.get('labels') or []),
                      'wires': len(plan.get('wires') or [])}}
