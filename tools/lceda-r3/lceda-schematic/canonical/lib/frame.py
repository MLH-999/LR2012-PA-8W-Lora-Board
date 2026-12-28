# -*- coding: utf-8 -*-
"""frame.py — v3.2 frame / title-block keepout hard gate (offline, deterministic).

Contract added to a plan (REQUIRED, no longer optional):
    "pageBounds": [x0, y0, x1, y1]        safe content area (frame margin already removed)
    "keepouts":   [{"id": "TITLE_BLOCK", "rect": [x0,y0,x1,y1], "reason": "..."}, ...]
    "frameVerified": true
    "frameEvidence": { "projectUuid": ..., "pageUuid": ..., "source": ..., "evidenceLevel": ... }

All checks use REAL geometry, not part centres:
  * bodies   — plan['bodies'] rectangles (absolute coords)
  * pins     — plan['pins'] anchors + plan['pinRot'] direction, modelled as a pin bar
               (anchor back along -dir for PIN_LEN, half-width PIN_HALF)
  * wires    — every segment of every wire polyline
  * labels   — the 30-long auto lead created by addNetLabel (same rule as offline.label_auto_wire)
  * flags    — the GND flag symbol box (same rule as offline._flag_rect)

Issue dicts have the same shape as plancheck issues: {'code','path','message','fix'}.
"""
import math

# ---- geometry model constants (documented; do NOT shrink to pass a plan) ---------------
PIN_LEN = 30.0        # pin bar length measured back from the connection point, along -pinRot
PIN_HALF = 6.0        # half width of the pin bar
LABEL_LEAD = 30.0     # addNetLabel auto wire length (same as offline.label_auto_wire)
FLAG_HALF_W = 10.0    # GND flag box: [x-10, y, x+10, y+19]
FLAG_HEIGHT = 19.0
HIT_TOL = 0.01        # overlap smaller than this is treated as touching (not a hit)

FRAME_CODES = ('PAGE_BOUNDS_MISSING', 'FRAME_NOT_VERIFIED', 'FRAME_EVIDENCE_MISSING', 'FRAME_EVIDENCE_MISMATCH',
               'KEEPOUTS_INVALID', 'KEEPOUTS_UNVERIFIED', 'BODY_OUT_OF_BOUNDS', 'BODY_KEEPOUT',
               'PIN_OUT_OF_BOUNDS', 'PIN_KEEPOUT', 'WIRE_OUT_OF_BOUNDS', 'WIRE_KEEPOUT',
               'LABEL_OUT_OF_BOUNDS', 'LABEL_KEEPOUT', 'FLAG_OUT_OF_BOUNDS', 'FLAG_KEEPOUT')


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _rect_ok(r):
    return isinstance(r, (list, tuple)) and len(r) == 4 and all(_is_num(x) for x in r) and r[0] < r[2] and r[1] < r[3]


def _dir(rot):
    return {0: (1.0, 0.0), 90: (0.0, 1.0), 180: (-1.0, 0.0), 270: (0.0, -1.0)}.get(rot, (1.0, 0.0))


def pin_rect(xy, rot):
    """Pin occupancy model: bar from the anchor back along -pinDir (toward the body), half-width PIN_HALF."""
    dx, dy = _dir(rot)
    bx, by = xy[0] - dx * PIN_LEN, xy[1] - dy * PIN_LEN
    return [min(xy[0], bx) - PIN_HALF, min(xy[1], by) - PIN_HALF,
            max(xy[0], bx) + PIN_HALF, max(xy[1], by) + PIN_HALF]


def label_lead(xy, rot, lead=None):
    dx, dy = _dir(rot)
    L = LABEL_LEAD if lead is None else lead
    return (xy[0], xy[1]), (xy[0] + L * dx, xy[1] + L * dy)


def flag_rect(x, y):
    return [x - FLAG_HALF_W, y, x + FLAG_HALF_W, y + FLAG_HEIGHT]


def rect_overlap(a, b, tol=HIT_TOL):
    x0 = max(a[0], b[0]); y0 = max(a[1], b[1])
    x1 = min(a[2], b[2]); y1 = min(a[3], b[3])
    return (x1 - x0) > tol and (y1 - y0) > tol


def seg_rect_hit(a, b, r, tol=HIT_TOL):
    """True if segment a-b runs inside rectangle r for more than tol (touching the edge is NOT a hit)."""
    x0, y0, x1, y1 = r
    dx, dy = b[0] - a[0], b[1] - a[1]
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - y0), (dy, y1 - a[1])):
        if abs(p) < 1e-12:
            if q < 0:
                return False
        else:
            t = q / p
            if p < 0:
                if t > t0:
                    t0 = t
            else:
                if t < t1:
                    t1 = t
            if t0 > t1:
                return False
    return (t1 - t0) * math.hypot(dx, dy) > tol


def rect_inside(inner, outer, tol=HIT_TOL):
    return (inner[0] >= outer[0] - tol and inner[1] >= outer[1] - tol
            and inner[2] <= outer[2] + tol and inner[3] <= outer[3] + tol)


def _paths_in_rect(pts, r, tol=HIT_TOL):
    for k in range(0, len(pts) - 3, 2):
        if seg_rect_hit((pts[k], pts[k + 1]), (pts[k + 2], pts[k + 3]), r, tol):
            return True
    return False


def _path_inside(pts, pb, tol=HIT_TOL):
    for k in range(0, len(pts), 2):
        if not (pb[0] - tol <= pts[k] <= pb[2] + tol and pb[1] - tol <= pts[k + 1] <= pb[3] + tol):
            return False
    return True


def get_contract(plan):
    """Return (pageBounds or None, keepouts list or None, list of contract issues)."""
    issues = []
    pb = plan.get('pageBounds')
    if not _rect_ok(pb):
        issues.append({'code': 'PAGE_BOUNDS_MISSING', 'path': 'pageBounds',
                       'message': 'pageBounds must be [x0,y0,x1,y1] (safe content area, frame margin removed); got %r' % (pb,),
                       'fix': 'Run `python frame_tool.py inspect ...` on the authorised page and stamp the verified frame, '
                              'or use the documented test fixture: `python plan_tool.py frame apply-fixture --plan p.json --fixture fixtures/frame/frame-A4-test.json`'})
        pb = None
    if plan.get('frameVerified') is not True:
        issues.append({'code': 'FRAME_NOT_VERIFIED', 'path': 'frameVerified',
                       'message': 'frameVerified must be true (frame / title-block geometry verified from evidence)',
                       'fix': 'Verify the page frame with frame_tool.py inspect (read-only) and set frameVerified=true only with evidence'})
    ev = plan.get('frameEvidence')
    if not isinstance(ev, dict):
        issues.append({'code': 'FRAME_EVIDENCE_MISSING', 'path': 'frameEvidence',
                       'message': 'frameEvidence is required: it binds pageBounds/keepouts to THIS projectUuid/pageUuid',
                       'fix': 'Add frameEvidence={projectUuid,pageUuid,source,evidenceLevel,...} produced by frame inspect / the test fixture'})
    else:
        for k in ('projectUuid', 'pageUuid'):
            if str(ev.get(k) or '') != str(plan.get(k) or ''):
                issues.append({'code': 'FRAME_EVIDENCE_MISMATCH', 'path': 'frameEvidence.' + k,
                               'message': 'frameEvidence.%s=%r does not match plan.%s=%r (frame geometry must be bound to this exact page)' % (k, ev.get(k), k, plan.get(k)),
                               'fix': 'Re-run frame inspect on this exact page (do NOT reuse another page A4 template coordinates)'})
    ko = plan.get('keepouts')
    keepouts = []
    if not isinstance(ko, list):
        issues.append({'code': 'KEEPOUTS_INVALID', 'path': 'keepouts',
                       'message': 'keepouts must be a list (may be empty only when absence of keepouts is verified)',
                       'fix': 'Add [{"id":"TITLE_BLOCK","rect":[x0,y0,x1,y1],"reason":"..."}]'})
    else:
        seen = set()
        for i, k in enumerate(ko):
            ok = (isinstance(k, dict) and isinstance(k.get('id'), str) and k.get('id') and _rect_ok(k.get('rect'))
                  and isinstance(k.get('reason'), str) and k.get('reason').strip())
            if not ok:
                issues.append({'code': 'KEEPOUTS_INVALID', 'path': 'keepouts[%d]' % i,
                               'message': 'keepout needs id (str), rect [x0,y0,x1,y1], reason (str); got %r' % (k,),
                               'fix': '{"id":"TITLE_BLOCK","rect":[x0,y0,x1,y1],"reason":"右下角标题栏禁放"}'})
                continue
            if k['id'] in seen:
                issues.append({'code': 'KEEPOUTS_INVALID', 'path': 'keepouts[%d].id' % i, 'message': 'duplicate keepout id %r' % k['id'], 'fix': 'keepout ids must be unique'})
                continue
            seen.add(k['id'])
            keepouts.append({'id': k['id'], 'rect': [float(v) for v in k['rect']], 'reason': k['reason']})
        if not ko and (not isinstance(ev, dict) or ev.get('extraKeepoutsChecked') is not True):
            issues.append({'code': 'KEEPOUTS_UNVERIFIED', 'path': 'keepouts',
                           'message': 'keepouts is empty but frameEvidence.extraKeepoutsChecked is not true',
                           'fix': 'Verify with frame inspect that the page has no keepout area, then set frameEvidence.extraKeepoutsChecked=true'})
    return pb, keepouts, issues


def collect(plan):
    """Enumerate the REAL geometry items used by the frame gate (also reused by fit-layout / render)."""
    pinrot = plan.get('pinRot') or {}
    pins = plan.get('pins') or {}
    bodies = plan.get('bodies') or {}
    wires = plan.get('wires') or []
    labels = plan.get('labels') or []
    flags = plan.get('flags') or []
    items = []   # dict: kind, key, path, shape ('rect'|'seg'), rect/tuple or (a,b), label
    for ref, r in bodies.items():
        if _rect_ok(r):
            items.append({'kind': 'BODY', 'key': ref, 'shape': 'rect', 'rect': [float(v) for v in r]})
    for ref, pm in pins.items():
        if not isinstance(pm, dict):
            continue
        for pn, xy in pm.items():
            if isinstance(xy, (list, tuple)) and len(xy) == 2 and all(_is_num(v) for v in xy):
                rot = pinrot.get('%s.%s' % (ref, pn), 0)
                items.append({'kind': 'PIN', 'key': '%s.%s' % (ref, pn), 'shape': 'rect', 'rect': pin_rect((float(xy[0]), float(xy[1])), rot)})
    for wi, w in enumerate(wires):
        if not isinstance(w, dict):
            continue
        pts = w.get('pts') or []
        if len(pts) >= 4 and len(pts) % 2 == 0 and all(_is_num(v) for v in pts):
            for k in range(0, len(pts) - 3, 2):
                items.append({'kind': 'WIRE', 'key': 'w%d' % wi, 'shape': 'seg', 'a': (float(pts[k]), float(pts[k + 1])), 'b': (float(pts[k + 2]), float(pts[k + 3]))})
    for li, lab in enumerate(labels):
        if not isinstance(lab, dict):
            continue
        ref, pn = lab.get('ref'), lab.get('pin')
        xy = (pins.get(ref) or {}).get(pn) if isinstance(pins.get(ref), dict) else None
        if isinstance(xy, (list, tuple)) and len(xy) == 2 and all(_is_num(v) for v in xy):
            rot = pinrot.get('%s.%s' % (ref, pn), 0)
            from . import anchor_model as _am
            a, b = label_lead((float(xy[0]), float(xy[1])), rot, _am.lead_for(plan, rot))
            items.append({'kind': 'LABEL', 'key': 'l%d:%s.%s' % (li, ref, pn), 'shape': 'seg', 'a': a, 'b': b})
    for fi, f in enumerate(flags):
        if isinstance(f, dict) and _is_num(f.get('x')) and _is_num(f.get('y')):
            items.append({'kind': 'FLAG', 'key': 'f%d' % fi, 'shape': 'rect', 'rect': flag_rect(float(f['x']), float(f['y']))})
    return items


def frame_issues(plan, pb=None, keepouts=None):
    """All frame / keepout violations for a plan (list of issue dicts). Works on partial plans without crashing."""
    if pb is None or keepouts is None:
        pb2, ko2, _ = get_contract(plan)
        pb = pb2 if pb is None else pb
        keepouts = ko2 if keepouts is None else keepouts
    out = []
    if pb is None:
        return out
    ko = keepouts or []
    for it in collect(plan):
        kind, key, shape = it['kind'], it['key'], it['shape']

        def add(code, msg, fix):
            out.append({'code': code, 'path': it.get('path') or ('%s.%s' % ({'BODY': 'bodies', 'PIN': 'pins', 'WIRE': 'wires', 'LABEL': 'labels', 'FLAG': 'flags'}.get(kind, kind.lower() + 's'), key)), 'message': msg, 'fix': fix})

        if shape == 'rect':
            r = it['rect']
            if not rect_inside(r, pb):
                add(kind + '_OUT_OF_BOUNDS', '%s rect %s is not inside pageBounds %s' % (key, [round(v, 2) for v in r], pb),
                    'Move the part / pin / flag back inside the safe content area (or run plan_tool.py fit-layout)')
            for k in ko:
                if rect_overlap(r, k['rect']):
                    add(kind + '_KEEPOUT', '%s rect %s overlaps keepout %s %s' % (key, [round(v, 2) for v in r], k['id'], k['rect']),
                        'Keep it out of keepout %s (%s); run plan_tool.py fit-layout or move the part' % (k['id'], k['reason']))
        else:
            a, b = it['a'], it['b']
            pts = list(a) + list(b)
            if not _path_inside(pts, pb):
                add(kind + '_OUT_OF_BOUNDS', '%s %s -> %s leaves pageBounds %s' % (key, a, b, pb),
                    'Re-route the wire/label lead inside pageBounds (or run fit-layout for a body-level shift)')
            for k in ko:
                if seg_rect_hit(a, b, k['rect']):
                    add(kind + '_KEEPOUT', '%s %s -> %s crosses keepout %s %s' % (key, a, b, k['id'], k['rect']),
                        'Re-route it away from keepout %s (%s)' % (k['id'], k['reason']))
    return out


def frame_stats(plan):
    items = collect(plan)
    pb = plan.get('pageBounds')
    ko = plan.get('keepouts') if isinstance(plan.get('keepouts'), list) else []
    return {'pageBounds': pb, 'keepouts': len(ko), 'keepoutIds': [k.get('id') for k in ko if isinstance(k, dict)],
            'bodies': sum(1 for i in items if i['kind'] == 'BODY'), 'pins': sum(1 for i in items if i['kind'] == 'PIN'),
            'wireSegments': sum(1 for i in items if i['kind'] == 'WIRE'), 'labelLeads': sum(1 for i in items if i['kind'] == 'LABEL'),
            'flags': sum(1 for i in items if i['kind'] == 'FLAG')}


def evidence_for(plan, fixture_id, source, evidence_level='TEST_FIXTURE', inspected_at='', extra=None):
    ev = {'projectUuid': plan.get('projectUuid'), 'pageUuid': plan.get('pageUuid'),
          'fixtureId': fixture_id, 'source': source, 'evidenceLevel': evidence_level,
          'inspectedAt': inspected_at or '', 'extraKeepoutsChecked': True}
    if extra:
        ev.update(extra)
    return ev
