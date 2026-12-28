# -*- coding: utf-8 -*-
"""textmodel.py — v3.3 pre-EDA text-box model for net-label text (evidence-calibrated).

WHY: real M3F/HY4F runs showed "offline 0 issue, real LBL-LBL": the old offline checks only looked at
bodies/pins/wires/flag, not at the *text boxes* that EDA draws for net labels.  This module predicts the
net-label text box BEFORE writing anything and lets `validate` / `fit-layout` / `compact-layout` fail
early with `LABEL_TEXT_OVERLAP` / `TEXT_BODY_OVERLAP` / `TEXT_KEEPOUT` / `TEXT_OUT_OF_BOUNDS`.

EVIDENCE (not a guess): widths / heights / anchor rules below were calibrated from the REAL final
readbacks that were delivered with rc2 (`tests/fixtures/readback/{f407,tps}/final_readback.json`):
  * 31 net-label text boxes; in every one the readback label anchor (x,y) is a corner of the text box
    (distance 0.0);
  * heights: 5.1 (horizontal labels) / 5.1 thickness (vertical labels);
  * width == sum of per-character widths (least squares over the 31 boxes: residual 0.0);
  * anchor rules (all 4 directions, from plan pinRot): 180 -> [x, y, x+W, y+H]; 270 -> [x-H, y, x, y+W].
    rot 0 / 90 were NOT present in the calibration set -> modelled by symmetry and flagged
    confidence='symmetric-assumption';
  * a string containing a character that was never observed (e.g. G, M ...) gets fallback width and is
    reported as TEXT_METRICS_UNVERIFIED for that label.

LIMITS (honest):
  * This is an empirical model for the label font of that EDA version; it is not a "official text
    measurement API" value.  Unseen characters / other EDA versions are unverified.
  * Designator / Value / other attribute text placement is chosen by EDA per symbol library
    (observed to vary by symbol: e.g. f407 U1 vs Y1 with the same rot place their designator
    differently).  We therefore do NOT hard-check it before EDA; it is reported as
    TEXT_METRICS_UNVERIFIED and stays covered by the final readback `textaudit.text_overlaps`
    (second gate, unchanged).
  * Rotated text box corners may differ by <1 unit from the real EDA box; overlap tests use a
    tolerance (OVERLAP_MIN_W/H = 0.5, the textaudit threshes) so hairline touches are not flagged.
"""
import re

# ---- calibration data (see deliverables/text/text-metrics-evidence.json) -------------------
LABEL_HEIGHT = 5.1
PER_CHAR_WIDTH = {'0': 3.95, '1': 4.24, '2': 4.24, '3': 3.56, '5': 3.22, 'A': 3.41, 'B': 3.15, 'C': 6.56,
                  'D': 4.07, 'E': 5.45, 'F': 5.85, 'I': 1.95, 'K': 3.14, 'L': 4.07, 'N': 4.25, 'O': 5.45,
                  'P': 3.41, 'R': 4.4, 'S': 4.65, 'T': 5.8, 'U': 4.1, 'V': 5.38, 'W': 6.65, 'X': 4.65, '_': 2.57}
FALLBACK_CHAR_WIDTH = 5.0
CALIBRATION = {'samples': 31, 'maxAbsErr': 0.0, 'mae': 0.0,
               'source': 'tests/fixtures/readback/f407+ tps final_readback.json (real EDA readbacks, delivered with rc2)'}

OVERLAP_MIN_W = 0.5
OVERLAP_MIN_H = 0.5
TEXT_TOL = 0.01


def _dir(rot):
    return {0: (1.0, 0.0), 90: (0.0, 1.0), 180: (-1.0, 0.0), 270: (0.0, -1.0)}.get(rot if rot in (0, 90, 180, 270) else 0, (1.0, 0.0))


def label_width(text):
    """Predicted text-box length for a net-label string; returns (width, unseen_chars)."""
    w = 0.0
    unseen = []
    for ch in str(text):
        if ch in PER_CHAR_WIDTH:
            w += PER_CHAR_WIDTH[ch]
        else:
            w += FALLBACK_CHAR_WIDTH
            if ch not in unseen:
                unseen.append(ch)
    return round(max(w, 1.0), 2), unseen


def _lead(plan, rot):
    from . import anchor_model
    return anchor_model.lead_for(plan, rot)


def label_anchor(plan, label):
    """Anchor = end of the addNetLabel lead: pin + lead(rot) * direction (v3.8: per-rot measured)."""
    xy = ((plan.get('pins') or {}).get(label.get('ref')) or {}).get(label.get('pin'))
    if not (isinstance(xy, (list, tuple)) and len(xy) == 2):
        return None, None
    rot = (plan.get('pinRot') or {}).get('%s.%s' % (label.get('ref'), label.get('pin')), 0)
    dx, dy = _dir(rot)
    L = _lead(plan, rot)
    return (round(xy[0] + L * dx, 4), round(xy[1] + L * dy, 4)), rot


def label_text_box(plan, label):
    """Predicted text box [x0,y0,x1,y1]; returns (box, info). box=None if pin unknown."""
    xy = ((plan.get('pins') or {}).get(label.get('ref')) or {}).get(label.get('pin'))
    if not (isinstance(xy, (list, tuple)) and len(xy) == 2):
        return None, {}
    rot = (plan.get('pinRot') or {}).get('%s.%s' % (label.get('ref'), label.get('pin')), 0)
    dx, dy = _dir(rot)
    L = _lead(plan, rot)
    ax, ay = xy[0] + L * dx, xy[1] + L * dy
    w, unseen = label_width(label.get('net', ''))
    h = LABEL_HEIGHT
    if rot == 180:
        box = [ax, ay, ax + w, ay + h]; conf = 'observed'
    elif rot == 270:
        box = [ax - h, ay, ax, ay + w]; conf = 'observed'
    elif rot == 0:
        # v3.8: MEASURED from rc9 readback texts: rot0 label box extends RIGHT of the anchor [ax, ay, ax+w, ay+h] (16/16 samples)
        box = [ax, ay, ax + w, ay + h]; conf = 'measured-right-of-anchor'
    elif rot == 90:
        box = [ax, ay - w, ax + h, ay]; conf = 'symmetric-assumption'
    else:
        box = [ax - w, ay, ax + h, ay + w]; conf = 'unknown-rotation'
    return [round(v, 3) for v in box], {'rot': rot, 'anchor': [round(ax, 3), round(ay, 3)], 'width': w, 'height': h,
                                         'unseenChars': unseen, 'confidence': conf}


def _ov(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return w, h


def _rect_hit(a, b, mw=OVERLAP_MIN_W, mh=OVERLAP_MIN_H):
    w, h = _ov(a, b)
    return w > mw and h > mh


def _seg_rect(a, b, r, tol=TEXT_TOL):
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
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
            if t0 > t1:
                return False
    import math
    return (t1 - t0) * math.hypot(dx, dy) > tol


def _rect_overlap(a, b, tol=TEXT_TOL):
    w, h = _ov(a, b)
    return w > tol and h > tol


def _inside(r, pb, tol=TEXT_TOL):
    return r[0] >= pb[0] - tol and r[1] >= pb[1] - tol and r[2] <= pb[2] + tol and r[3] <= pb[3] + tol


def text_issues(plan):
    """Hard (blocking) pre-EDA text-box issues for NET-LABEL text only (empirically calibrated)."""
    out = []
    labels = plan.get('labels') or []
    pins = plan.get('pins') or {}
    bodies = plan.get('bodies') or {}
    pinrot = plan.get('pinRot') or {}
    pb = plan.get('pageBounds') if isinstance(plan.get('pageBounds'), list) and len(plan.get('pageBounds')) == 4 else None
    keepouts = plan.get('keepouts') if isinstance(plan.get('keepouts'), list) else []
    boxes = []
    for li, lab in enumerate(labels):
        if not isinstance(lab, dict):
            continue
        box, info = label_text_box(plan, lab)
        if box is None:
            continue
        boxes.append((li, lab, box, info))
    # 1) label text vs other label text
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            li, la, ba, ia = boxes[i]; lj, lb, bj, ib = boxes[j]
            w, h = _ov(ba, bj)
            if w > OVERLAP_MIN_W and h > OVERLAP_MIN_H:
                out.append({'code': 'LABEL_TEXT_OVERLAP', 'path': 'labels[%d]' % li,
                            'message': 'net-label text %r [%s] overlaps net-label text %r [%s] by %.1f x %.1f (predicted boxes %s vs %s; conf %s/%s)' % (
                                la.get('net'), '%s.%s' % (la.get('ref'), la.get('pin')), lb.get('net'), '%s.%s' % (lb.get('ref'), lb.get('pin')), w, h,
                                [round(v, 1) for v in ba], [round(v, 1) for v in bj], ia.get('confidence'), ib.get('confidence')),
                            'fix': 'space the anchors / shorten the net names / flip label direction; then re-run validate (and fit-layout if needed)'})
    # 2) label text vs bodies, keepouts, pageBounds; lead through own body (inward pin symptom)
    for li, lab, box, info in boxes:
        ref, pin = lab.get('ref'), lab.get('pin')
        for ref2, r in bodies.items():
            if isinstance(r, list) and len(r) == 4 and _rect_hit(box, r):
                w, h = _ov(box, r)
                out.append({'code': 'TEXT_BODY_OVERLAP', 'path': 'labels[%d]' % li,
                            'message': 'net-label text %r [%s.%s] box %s overlaps body %s %s by %.1f x %.1f' % (
                                lab.get('net'), ref, pin, [round(v, 1) for v in box], ref2, [round(v, 1) for v in r], w, h),
                            'fix': 'move the part / change label direction / shorten net name so the label text does not sit on a body'})
        for k in keepouts:
            if isinstance(k, dict) and isinstance(k.get('rect'), list) and len(k['rect']) == 4 and _rect_hit(box, k['rect']):
                w, h = _ov(box, k['rect'])
                out.append({'code': 'TEXT_KEEPOUT', 'path': 'labels[%d]' % li,
                            'message': 'net-label text %r [%s.%s] box %s overlaps keepout %s %s by %.1f x %.1f' % (
                                lab.get('net'), ref, pin, [round(v, 1) for v in box], k.get('id'), k['rect'], w, h),
                            'fix': 'keep the LABEL TEXT box out of keepouts too (move anchor / flip direction); fit-layout also avoids text boxes'})
        if pb is not None and not _inside(box, pb):
            out.append({'code': 'TEXT_OUT_OF_BOUNDS', 'path': 'labels[%d]' % li,
                        'message': 'net-label text %r [%s.%s] box %s is not inside pageBounds %s' % (lab.get('net'), ref, pin, [round(v, 1) for v in box], pb),
                        'fix': 'move the anchor / flip the label so the whole text box stays inside the safe content area'})
        # inward pin / label lead through its own body -> must fail early (needs authorised scratch to verify symbol)
        own = bodies.get(ref)
        xy = (pins.get(ref) or {}).get(pin) if isinstance(pins.get(ref), dict) else None
        if isinstance(own, list) and len(own) == 4 and isinstance(xy, (list, tuple)) and len(xy) == 2:
            rot = pinrot.get('%s.%s' % (ref, pin), 0)
            dx, dy = _dir(rot)
            a = (xy[0], xy[1]); b = (xy[0] + _lead(plan, rot) * dx, xy[1] + _lead(plan, rot) * dy)
            if _seg_rect(a, b, own) or _rect_overlap(box, own):
                out.append({'code': 'LABEL_THROUGH_SELF_BODY', 'path': 'labels[%d]' % li,
                            'message': 'label %r on %s.%s: lead %s->%s passes through (or text box overlaps) its OWN body %s -> pin direction looks INWARD / symbol pinRot is not trustworthy' % (
                                lab.get('net'), ref, pin, a, b, [round(v, 1) for v in own]),
                            'fix': 'verify this symbol pin direction on an AUTHORISED scratch page (library side/rotation is not proof); non-standard / inward pins stay BLOCKED until measured'})
    return out


def text_metrics_report(plan):
    """What is verified vs unverified about the text model (reported in validate stats / preview)."""
    labels = plan.get('labels') or []
    unseen = set(); confs = {}
    for lab in labels:
        if not isinstance(lab, dict):
            continue
        _, info = label_text_box(plan, lab)
        if not info:
            continue
        confs[info.get('confidence')] = confs.get(info.get('confidence'), 0) + 1
        unseen.update(info.get('unseenChars') or [])
    unverified = ['TEXT_METRICS_UNVERIFIED:designator/value (EDA places attr text per symbol library; not hard-checked pre-EDA; final readback textaudit is the second gate)']
    if unseen:
        unverified.append('TEXT_METRICS_UNVERIFIED:unseen-chars %s' % ''.join(sorted(unseen)))
    if confs.get('symmetric-assumption'):
        unverified.append('TEXT_METRICS_UNVERIFIED:rot-0/90-label-box by symmetry (%d labels; rot 180/270 were observed)' % confs['symmetric-assumption'])
    return {'labelsModelled': len(labels), 'labelConfidence': confs, 'unseenChars': sorted(unseen),
            'height': LABEL_HEIGHT, 'calibration': CALIBRATION,
            'unverified': unverified,
            'source': 'empirical calibration on real rc2 final readbacks (f407+tps, 31 label boxes, width residual 0.0)'}


def wire_issues(plan):
    """v3.23: wire-length aware pre-collision check.

    Every wire segment (full length) is checked against the (predicted) net-label text boxes and the
    part bodies it does not belong to.  Returns issue dicts like text_issues.
    """
    out = []
    wires = plan.get('wires') or []
    labels = plan.get('labels') or []
    bodies = plan.get('bodies') or {}
    pins = plan.get('pins') or {}
    if not wires:
        return out
    boxes = []
    for li, lab in enumerate(labels):
        if not isinstance(lab, dict):
            continue
        box, info = label_text_box(plan, lab)
        if box is not None:
            boxes.append((li, lab, box))
    # pin -> set of refs that own pins touching this point
    pin_pts = []
    for ref, pm in pins.items():
        if isinstance(pm, dict):
            for pn, xy in pm.items():
                if isinstance(xy, (list, tuple)) and len(xy) == 2:
                    pin_pts.append((float(xy[0]), float(xy[1]), ref, pn))

    def _touch(a, ref):
        return any(abs(a[0] - x) <= 0.6 and abs(a[1] - y) <= 0.6 and r == ref for x, y, r, _p in pin_pts)

    for wi, w in enumerate(wires):
        pts = w.get('pts') or []
        for k in range(0, len(pts) - 3, 2):
            a = (float(pts[k]), float(pts[k + 1])); b = (float(pts[k + 2]), float(pts[k + 3]))
            for li, lab, box in boxes:
                if _seg_rect(a, b, box):
                    out.append({'code': 'WIRE_TEXT_OVERLAP', 'path': 'wires[%d]' % wi,
                                'message': 'wire w%d %s->%s passes through label text %r [%s.%s] box %s' % (
                                    wi, a, b, lab.get('net'), lab.get('ref'), lab.get('pin'), [round(v, 1) for v in box]),
                                'fix': 'move/reroute the wire or the label so the wire does not cross label text'})
            for ref, r in bodies.items():
                if not (isinstance(r, list) and len(r) == 4):
                    continue
                # the wire is allowed to END on a pin of this part (its own connection) but not run through the body
                if _seg_rect(a, b, r) and not (_touch(a, ref) and _touch(b, ref)):
                    out.append({'code': 'WIRE_BODY_OVERLAP', 'path': 'wires[%d]' % wi,
                                'message': 'wire w%d %s->%s passes through body %s %s (not both ends on its pins)' % (
                                    wi, a, b, ref, [round(v, 1) for v in r]),
                                'fix': 'reroute the wire around the body'})
    return out
