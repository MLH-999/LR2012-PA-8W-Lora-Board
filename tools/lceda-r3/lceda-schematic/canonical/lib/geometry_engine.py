# -*- coding: utf-8 -*-
"""geometry_engine.py — unified schematic geometry audit (rc27.3, Codex proposal P0).

One place to answer: "are any two drawn things too close / overlapping / touching illegally?"
It is a hard gate: any returned issue must block the plan (no warnings-only for geometry).

Geometry models
---------------
  * rectangles  : part bodies, keepout, page bounds, net-label text boxes, GND flag boxes
  * segments    : wires (polyline segments) and label auto-leads
  * points      : pins (wire endpoints, T nodes)

Electrical semantics come from a union-find over the SAME geometric connectivity rules that
`lib.offline.simulate` uses (wire endpoint on a wire, pin at wire endpoint, flag on wire, label
lead end on wire).  Same-net touching (T branch / pin junction) is LEGAL.  A proper orthogonal
X crossover (both segments cross strict interiors, no common endpoint) is LEGAL in schematic
convention (no junction dot) and is reported as `notices` (quality metric), not an error.
Everything else that is closer than the clearance is a hard issue with the two objects, their
coordinates, nets and a suggested action.

Thresholds (configurable; defaults preserve the existing fixtures):
  minBodyGap        5.0   two part bodies: edge-to-edge gap (edge contact = 0 is always an error)
  minWireClearance  1.0   wire / label-lead to other net's wire, body, pin, keepout, flag
  textClearance     0.5   text box overlap (any axis overlap below this threshold is still flagged)
  pageMargin        0.5   conductor must stay this far from pageBounds edge
"""
import math

from . import clearance as _cl
from . import offline as _off
from . import textmodel as _tm

DEFAULTS = {
    'minBodyGap': 5.0,
    'minWireClearance': 1.0,
    'minWireTextClearance': 1.0,
    'edgeMargin': 0.5,
    'textOverlapMin': 0.01,
}


def thresholds(plan, cfg=None):
    th = dict(DEFAULTS)
    cfg = cfg or {}
    meta = plan.get('meta') if isinstance(plan.get('meta'), dict) else {}
    ar = meta.get('autoroute') if isinstance(meta.get('autoroute'), dict) else {}
    if 'minWireClearance' not in cfg and isinstance(ar.get('clearance'), (int, float)):
        th['minWireClearance'] = float(ar['clearance'])
    for k in DEFAULTS:
        if k in cfg and cfg[k] is not None:
            try:
                th[k] = float(cfg[k])
            except Exception:
                pass
    return th


# --------------------------------------------------------------------------- union-find / groups

class _UF:
    def __init__(self):
        self.p = {}

    def find(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[ra] = rb


def connectivity_groups(plan):
    """Return {node -> group root} for wires / labels / flags / pins using offline's touch rules."""
    uf = _UF()
    pins = plan.get('pins') or {}
    wires = plan.get('wires') or []
    labels = plan.get('labels') or []
    flags = plan.get('flags') or []

    def key(pt):
        return (round(float(pt[0]), 2), round(float(pt[1]), 2))

    pin_xy = {}
    for ref, pm in pins.items():
        for pn, xy in (pm or {}).items():
            pin_xy.setdefault(key(xy), []).append(('pin', ref, pn))

    segs = []   # (wg_node_or_None, a, b)
    for wi, w in enumerate(wires):
        uf.find(('wg', wi))
        pts = w.get('pts') or []
        for k in range(0, len(pts) - 3, 2):
            segs.append((('wg', wi), (pts[k], pts[k + 1]), (pts[k + 2], pts[k + 3])))
    for fi, f in enumerate(flags):
        uf.find(('flag', fi))
    for li, lab in enumerate(labels):
        uf.union(('label', li), ('pin', lab.get('ref'), lab.get('pin')))

    # wire-segment vs pins (segment endpoints only, per offline.simulate)
    for (node, a, b) in segs:
        for e in (a, b):
            for pnode in pin_xy.get(key(e), []):
                uf.union(node, pnode)
    # wire endpoint on any other wire segment (including mid segment -> T junction)
    for i, (node, a, b) in enumerate(segs):
        for e in (a, b):
            for j, (node2, c, d) in enumerate(segs):
                if i == j or node == node2:
                    continue
                if _off._on_seg(e, c, d):
                    uf.union(node, node2)
    # flags on wire / pin
    for fi, f in enumerate(flags):
        fp = (f.get('x'), f.get('y'))
        for (node, a, b) in segs:
            if _off._on_seg(fp, a, b):
                uf.union(('flag', fi), node)
        for pnode in pin_xy.get(key(fp), []):
            uf.union(('flag', fi), pnode)
    # label auto-lead end on wire / pin
    for li, lab in enumerate(labels):
        try:
            e = _off.label_auto_wire(plan, lab)[1]
        except Exception:
            continue
        for (node, a, b) in segs:
            if _off._on_seg(e, a, b):
                uf.union(('label', li), node)
        for pnode in pin_xy.get(key(e), []):
            uf.union(('label', li), pnode)

    # ---- names per group
    gnames = {}

    def add(node, name):
        r = uf.find(node)
        if name:
            gnames.setdefault(r, set()).add(str(name))

    for wi, w in enumerate(wires):
        if w.get('net'):
            add(('wg', wi), w.get('net'))
    for li, lab in enumerate(labels):
        add(('label', li), lab.get('net'))
    for fi in range(len(flags)):
        add(('flag', fi), 'GND')
    roots = {n: uf.find(n) for n in list(uf.p)}
    return {'root': roots, 'names': gnames}


def _effective_net(groups, node, fallback=None):
    r = groups['root'].get(node)
    names = sorted(groups['names'].get(r, ())) if r is not None else []
    if len(names) == 1:
        return names[0]
    if names:
        return '+'.join(names)      # conflict group: treat as its own distinct "net"
    return fallback if fallback is not None else ('?' + str(r))


def _group_names(groups, node):
    r = groups['root'].get(node)
    return tuple(sorted(groups['names'].get(r, ()))) if r is not None else ()


# --------------------------------------------------------------------------- audit

def audit(plan, cfg=None):
    """Return {'ok', 'issues': [...], 'notices': [...], 'stats', 'thresholds'}.

    Issue dict fields: code, severity='error', objects [..], xy [x,y], nets [..], message,
    suggestion.
    """
    th = thresholds(plan, cfg)
    clr = th['minWireClearance']
    body_gap = th['minBodyGap']
    edge = th['edgeMargin']
    tclr = th['minWireTextClearance']
    issues = []
    notices = []
    stats = {}

    def add(code, objects, xy, nets, message, suggestion='', **kw):
        rec = {'code': code, 'severity': 'error', 'objects': list(objects), 'xy': [round(float(xy[0]), 2), round(float(xy[1]), 2)],
               'nets': list(nets or []), 'message': message, 'suggestion': suggestion}
        rec.update(kw)
        issues.append(rec)

    bodies = plan.get('bodies') or {}
    pins = plan.get('pins') or {}
    refs = [p.get('ref') for p in (plan.get('parts') or []) if isinstance(p, dict) and p.get('ref')]
    groups = connectivity_groups(plan)
    stats['groups'] = len(groups['names'])

    # ---------------------------------------------------------------- bodies vs bodies (positive gap)
    for i in range(len(refs)):
        for j in range(i + 1, len(refs)):
            a, b = bodies.get(refs[i]), bodies.get(refs[j])
            if not (isinstance(a, list) and len(a) == 4 and isinstance(b, list) and len(b) == 4):
                continue
            g = _cl._gap(a, b)
            if g <= 1e-9:
                add('BODY_EDGE_COLLISION', [refs[i], refs[j]], ((a[0] + a[2] + b[0] + b[2]) / 4.0, (a[1] + a[3] + b[1] + b[3]) / 4.0),
                    [], '器件 %s 与 %s 的边缘接触/重叠（gap=0）' % (refs[i], refs[j]),
                    '移动其中一个器件，使本体边缘间距 >= %.1f' % body_gap, gap=0.0)
            elif g < body_gap - 1e-9:
                add('BODY_CLEARANCE', [refs[i], refs[j]], ((a[0] + a[2] + b[0] + b[2]) / 4.0, (a[1] + a[3] + b[1] + b[3]) / 4.0),
                    [], '器件 %s 与 %s 的本体间距 %.2f < %.2f' % (refs[i], refs[j], g, body_gap),
                    '增大两器件间距到 >= %.1f' % body_gap, gap=round(g, 3))

    # ---------------------------------------------------------------- conductors
    # items: wires (segment list) + label leads
    cond = []   # {'node': node, 'net': eff_net, 'a','b','tag','kind', ...}
    for wi, w in enumerate(plan.get('wires') or []):
        node = ('wg', wi)
        eff = _effective_net(groups, node, w.get('net'))
        gnames_w = _group_names(groups, node)
        pts = w.get('pts') or []
        for k in range(0, len(pts) - 3, 2):
            cond.append({'a': (pts[k], pts[k + 1]), 'b': (pts[k + 2], pts[k + 3]), 'net': eff,
                         'rawNet': w.get('net'), 'tag': 'wire%d' % wi, 'kind': 'wire', 'wi': wi, 'node': node,
                         'names': gnames_w})
    for li, lab in enumerate(plan.get('labels') or []):
        try:
            a, b = _off.label_auto_wire(plan, lab)
        except Exception:
            continue
        node = ('label', li)
        eff = _effective_net(groups, node, lab.get('net'))
        cond.append({'a': (a[0], a[1]), 'b': (b[0], b[1]), 'net': eff, 'rawNet': lab.get('net'),
                     'tag': 'label%d:%s.%s' % (li, lab.get('ref'), lab.get('pin')), 'kind': 'label', 'li': li, 'node': node,
                     'names': _group_names(groups, node)})
    stats['conductors'] = len(cond)

    keepouts = [k.get('rect') for k in (plan.get('keepouts') or []) if isinstance(k, dict) and isinstance(k.get('rect'), list) and len(k['rect']) == 4]
    pb = plan.get('pageBounds') if isinstance(plan.get('pageBounds'), list) and len(plan.get('pageBounds')) == 4 else None

    # text boxes (net labels)
    textboxes = []
    for li, lab in enumerate(plan.get('labels') or []):
        try:
            box, _info = _tm.label_text_box(plan, lab)
        except Exception:
            box = None
        if box:
            textboxes.append((li, lab, box))
    # flag boxes
    flagboxes = []
    for fi, f in enumerate(plan.get('flags') or []):
        try:
            flagboxes.append((fi, [f['x'] - 10, f['y'], f['x'] + 10, f['y'] + 19]))
        except Exception:
            pass

    stats['textboxes'] = len(textboxes)
    stats['flagboxes'] = len(flagboxes)

    # grid spatial index for bodies
    buckets = {}

    def bucket_key(x, y, cell=100.0):
        return (int(math.floor(x / cell)), int(math.floor(y / cell)))

    for rname in refs:
        r = bodies.get(rname)
        if isinstance(r, list) and len(r) == 4:
            for cx in range(bucket_key(r[0], r[1])[0], bucket_key(r[2], r[3])[0] + 1):
                for cy in range(bucket_key(r[0], r[1])[1], bucket_key(r[2], r[3])[1] + 1):
                    buckets.setdefault((cx, cy), []).append(rname)

    nearby = lambda pt: {n for cx in range(bucket_key(pt[0], pt[1])[0] - 1, bucket_key(pt[0], pt[1])[0] + 2)
                         for cy in range(bucket_key(pt[0], pt[1])[1] - 1, bucket_key(pt[0], pt[1])[1] + 2)
                         for n in buckets.get((cx, cy), ())}

    for c in cond:
        a, b = c['a'], c['b']
        if c['kind'] == 'label':
            # own label text box is never an obstacle to its own lead
            pass
        # --- body clearance / through
        cand = nearby(a) | nearby(b)
        for rname in cand:
            r = bodies.get(rname)
            if not (isinstance(r, list) and len(r) == 4):
                continue
            ov = _off._seg_rect_len(a, b, r)
            # is one endpoint a pin of this body (own pin connection)?
            at_pin = any(abs(a[0] - xy[0]) < 1e-6 and abs(a[1] - xy[1]) < 1e-6 or
                         abs(b[0] - xy[0]) < 1e-6 and abs(b[1] - xy[1]) < 1e-6
                         for xy in ((pins.get(rname) or {}).values()))
            if ov > 0.01:
                add('WIRE_BODY_COLLISION', [c['tag'], rname], ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2),
                    [c['net']], '%s (net=%s) 穿过器件 %s 本体，重叠 %.2f' % (c['tag'], c['net'], rname, ov),
                    '移动导线或器件，让导线绕开本体（保持 %.1f 间距）' % clr, overlap=round(ov, 2))
                continue
            d = _cl._seg_rect_dist(a, b, r)
            if d < clr - 1e-9 and not at_pin:
                add('WIRE_BODY_CLEARANCE', [c['tag'], rname], ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2),
                    [c['net']], '%s (net=%s) 距器件 %s 本体 %.2f < %.2f' % (c['tag'], c['net'], rname, d, clr),
                    '让导线离本体至少 %.1f' % clr, gap=round(d, 3))

        # --- pins: a wire must not pass through / graze other pins
        for rname, pm in pins.items():
            for pn, xy in (pm or {}).items():
                if not (isinstance(xy, list) and len(xy) == 2):
                    continue
                if (abs(a[0] - xy[0]) < 1e-6 and abs(a[1] - xy[1]) < 1e-6) or (abs(b[0] - xy[0]) < 1e-6 and abs(b[1] - xy[1]) < 1e-6):
                    continue
                d = _cl._seg_pt_dist(a, b, xy)
                if d < clr - 1e-9:
                    add('WIRE_PIN_COLLISION', [c['tag'], '%s.%s' % (rname, pn)], xy, [c['net']],
                        '%s (net=%s) 距引脚 %s.%s 仅 %.2f（该引脚不是本线端点）' % (c['tag'], c['net'], rname, pn, d),
                        '让导线绕开其它引脚（>= %.1f）' % clr, gap=round(d, 3))

        # --- keepouts
        for ki, k in enumerate(keepouts):
            d = _cl._seg_rect_dist(a, b, k)
            if d < clr - 1e-9:
                add('WIRE_KEEPOUT_CLEARANCE', [c['tag'], 'keepout%d' % ki], ((k[0] + k[2]) / 2, (k[1] + k[3]) / 2), [c['net']],
                    '%s 距 keepout %d 仅 %.2f < %.2f' % (c['tag'], ki, d, clr), '移开导线或器件；不得缩小 keepout', gap=round(d, 3))

        # --- page bounds (edge margin)
        if pb:
            if (min(a[0], b[0]) < pb[0] + edge - 1e-9 or max(a[0], b[0]) > pb[2] - edge + 1e-9
                    or min(a[1], b[1]) < pb[1] + edge - 1e-9 or max(a[1], b[1]) > pb[3] - edge + 1e-9):
                add('WIRE_OUT_OF_BOUNDS', [c['tag']], ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), [c['net']],
                    '%s 超出页面可用边界（边距 %.1f）' % (c['tag'], edge), '把导线收回 pageBounds 内（留边距）')

        # --- label text boxes
        for li, lab, box in textboxes:
            if c['kind'] == 'label' and c.get('li') == li:
                continue        # own label lead
            d = _cl._seg_rect_dist(a, b, box)
            if d < tclr - 1e-9:
                add('TEXT_WIRE_CLEARANCE', [c['tag'], 'label_text%d' % li], ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2),
                    [c['net'], lab.get('net')],
                    '%s 距标签文字框 %d (%s) 仅 %.2f < %.2f' % (c['tag'], li, lab.get('net'), d, tclr),
                    '移开导线或标签文字框，至少 %.1f' % tclr, gap=round(d, 3))

        # --- flags
        for fi, fbox in flagboxes:
            fnode = ('flag', fi)
            same = groups['root'].get(c['node']) == groups['root'].get(fnode)
            if same:
                continue        # same net (GND) touching its flag is legal
            d = _cl._seg_rect_dist(a, b, fbox)
            if d < clr - 1e-9:
                add('WIRE_FLAG_CLEARANCE', [c['tag'], 'flag%d' % fi], ((fbox[0] + fbox[2]) / 2, (fbox[1] + fbox[3]) / 2),
                    [c['net']], '%s 距 GND flag %d 仅 %.2f < %.2f' % (c['tag'], fi, d, clr),
                    '让导线离其它网络的 flag >= %.1f' % clr, gap=round(d, 3))

    # ---------------------------------------------------------------- conductor pairs (net-aware)
    n = len(cond)
    for i in range(n):
        ci = cond[i]
        for j in range(i + 1, n):
            cj = cond[j]
            if ci['node'] == cj['node']:
                continue
            if ci['kind'] == 'wire' and cj['kind'] == 'wire' and ci['wi'] == cj['wi']:
                continue
            # Same net only when the group carries exactly one name (or is an unnamed structural
            # group wholly inside one root).  A group with TWO names is a short/conflict group:
            # it must NOT be treated as a legal same-net touch.
            _ni = ci.get('names', ()); _nj = cj.get('names', ())
            if _ni and _nj:
                same = (_ni == _nj and len(_ni) == 1)
            elif not _ni and not _nj:
                same = (groups['root'].get(ci['node']) == groups['root'].get(cj['node']))
            else:
                same = False
            if same:
                continue        # same electrical group: T branch / shared pin is legal
            d = _cl._seg_seg_dist(ci['a'], ci['b'], cj['a'], cj['b'])
            if d < clr - 1e-9:
                if _cl.proper_crossing(ci['a'], ci['b'], cj['a'], cj['b']):
                    # orthogonal X crossover without junction dot: standard schematic crossing, not connected
                    notices.append({'code': 'WIRE_CROSSING', 'objects': [ci['tag'], cj['tag']],
                                    'nets': [ci['net'], cj['net']],
                                    'xy': [ci['a'][0] if ci['a'][0]==ci['b'][0] else cj['a'][0],
                                           ci['a'][1] if ci['a'][1]==ci['b'][1] else cj['a'][1]],
                                    'message': '%s (net=%s) 与 %s (net=%s) 正交交叉（无节点，仍不连通）' % (
                                        ci['tag'], ci['net'], cj['tag'], cj['net'])})
                    continue
                add('WIRE_WIRE_COLLISION', [ci['tag'], cj['tag']],
                    ((ci['a'][0] + ci['b'][0] + cj['a'][0] + cj['b'][0]) / 4, (ci['a'][1] + ci['b'][1] + cj['a'][1] + cj['b'][1]) / 4),
                    [ci['net'], cj['net']],
                    '%s (net=%s) 与 %s (net=%s) 间距 %.2f < %.2f（接触/重叠/T 型或端点相碰）' % (
                        ci['tag'], ci['net'], cj['tag'], cj['net'], d, clr),
                    '改走线：同网可 T 分支；不同网只允许正交交叉（不得端点接触/重叠）；间距需 >= %.1f' % clr,
                    gap=round(d, 3))

    # ---------------------------------------------------------------- text vs text and text vs text
    for i in range(len(textboxes)):
        li, lab, box = textboxes[i]
        for j in range(i + 1, len(textboxes)):
            lj, labj, boxj = textboxes[j]
            w = min(box[2], boxj[2]) - max(box[0], boxj[0])
            h = min(box[3], boxj[3]) - max(box[1], boxj[1])
            if w > th['textOverlapMin'] and h > th['textOverlapMin']:
                add('TEXT_TEXT_OVERLAP', ['label_text%d' % li, 'label_text%d' % lj],
                    ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), [lab.get('net'), labj.get('net')],
                    '标签文字框 %d (%s) 与 %d (%s) 重叠 %.1fx%.1f' % (li, lab.get('net'), lj, labj.get('net'), w, h),
                    '移开两个标签锚点 / 缩短网名')
        # label text box vs part body (hard; existing textmodel.label may also report)
        for rname in refs:
            r = bodies.get(rname)
            if not (isinstance(r, list) and len(r) == 4):
                continue
            w = min(box[2], r[2]) - max(box[0], r[0])
            h = min(box[3], r[3]) - max(box[1], r[1])
            if w > th['textOverlapMin'] and h > th['textOverlapMin']:
                add('TEXT_BODY_OVERLAP', ['label_text%d' % li, rname],
                    ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), [lab.get('net')],
                    '标签文字框 %d (%s) 压住器件 %s 本体 %.1fx%.1f' % (li, lab.get('net'), rname, w, h),
                    '移开标签锚点/器件或改变标签方向')

    # ---------------------------------------------------------------- flag boxes vs bodies (contact = collision)
    for fi, fbox in flagboxes:
        for rname in refs:
            r = bodies.get(rname)
            if isinstance(r, list) and len(r) == 4:
                g = _cl._gap(fbox, r)
                if g <= 1e-9:
                    add('FLAG_BODY_COLLISION', ['flag%d' % fi, rname], ((fbox[0] + fbox[2]) / 2, (fbox[1] + fbox[3]) / 2),
                        ['GND'], 'GND flag %d 与器件 %s 接触/重叠' % (fi, rname), '移开 flag 或器件')
    for fi in range(len(flagboxes)):
        for fj in range(fi + 1, len(flagboxes)):
            if _cl._gap(flagboxes[fi][1], flagboxes[fj][1]) <= 1e-9:
                add('FLAG_FLAG_COLLISION', ['flag%d' % fi, 'flag%d' % fj],
                    ((flagboxes[fi][1][0] + flagboxes[fi][1][2]) / 2, (flagboxes[fi][1][1] + flagboxes[fi][1][3]) / 2),
                    ['GND'], 'GND flag %d 与 flag %d 重叠' % (fi, fj), '移开其中一个 flag')

    # ---------------------------------------------------------------- dedupe (keep order)
    seen = set(); out = []
    for it in issues:
        k = (it['code'], tuple(it['objects']), it['message'])
        if k in seen:
            continue
        seen.add(k); out.append(it)

    stats.update({'bodies': len(refs), 'wires': len(plan.get('wires') or []), 'labels': len(plan.get('labels') or []),
                  'issues': len(out), 'notices': len(notices)})
    return {'ok': not out, 'issues': out, 'issueCount': len(out), 'notices': notices, 'noticeCount': len(notices),
            'stats': stats, 'thresholds': th}


def summary(res):
    from collections import Counter
    return {'ok': res.get('ok'), 'issueCount': res.get('issueCount', 0),
            'codes': dict(Counter(i['code'] for i in res.get('issues', []))),
            'noticeCount': res.get('noticeCount', 0),
            'thresholds': res.get('thresholds')}
