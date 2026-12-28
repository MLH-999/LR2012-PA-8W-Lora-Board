# -*- coding: utf-8 -*-
"""render_plan.py — pre-drawing preview for a schematic plan (v3.2, offline, PIL only).

Shows: frame safe area (pageBounds), keepout zones (title block), parts + designators, pins (bar model),
wires, label auto leads, GND flags, and collision highlights (frame/keepout issues in RED).

The preview is a *design review aid* produced BEFORE any EDA authorisation request.  It is not an EDA
screenshot and never claims real DRC.
"""
import math
import os
import re

NET_COLORS = {
    'GND': '#2e7d32', '3V3': '#e65100', '5V': '#c62828', 'VCC': '#c62828', 'VIN': '#c62828',
    'XI': '#1565c0', 'XO': '#6a1b9a', 'NRST': '#00838f', 'SWDIO': '#ad1457', 'SWCLK': '#ad1457',
}
DEFAULT_COLORS = ['#1565c0', '#6a1b9a', '#00838f', '#ad1457', '#f9a825', '#2e7d32', '#5d4037', '#0277bd', '#c62828', '#4527a0']


def _fhex(hexs, alpha=255):
    hexs = hexs.lstrip('#')
    return (int(hexs[0:2], 16), int(hexs[2:4], 16), int(hexs[4:6], 16), alpha)


def _font(size):
    try:
        from PIL import ImageFont
    except Exception:
        return None
    cands = [os.environ.get('PLAN_PREVIEW_FONT'), r'C:\Windows\Fonts\msyh.ttc', r'C:\Windows\Fonts\simhei.ttf',
             'msyh.ttc', 'DejaVuSans.ttf', 'arial.ttf']
    for c in cands:
        if c and os.path.exists(c):
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                continue
    try:
        return ImageFont.load_default()
    except Exception:
        return None


def _net_color(net, idx):
    if not net:
        return '#888888'
    u = str(net).upper()
    for k, v in NET_COLORS.items():
        if u == k or u.startswith(k + '_') or ('/' + k) in u:
            return v
    return DEFAULT_COLORS[idx % len(DEFAULT_COLORS)]


def _view(plan, mode='page'):
    """View rectangle in plan coords.

    mode='page' (default) -> union(pageBounds, geometry): shows the whole safe area + keepout.
    mode='content' -> bounding box of the geometry only (padded): a zoomed view for inspecting parts/pins.
    """
    if mode == 'content':
        xs = []; ys = []
        for r in (plan.get('bodies') or {}).values():
            if isinstance(r, list) and len(r) == 4:
                xs += [r[0], r[2]]; ys += [r[1], r[3]]
        for pm in (plan.get('pins') or {}).values():
            if isinstance(pm, dict):
                for xy in pm.values():
                    if isinstance(xy, list) and len(xy) == 2:
                        xs.append(xy[0]); ys.append(xy[1])
        for w in plan.get('wires', []):
            pts = w.get('pts') or []
            xs += [v for i, v in enumerate(pts) if i % 2 == 0]; ys += [v for i, v in enumerate(pts) if i % 2 == 1]
        for f in plan.get('flags', []):
            if isinstance(f, dict):
                xs += [f.get('x', 0) - 10, f.get('x', 0) + 10]; ys += [f.get('y', 0), f.get('y', 0) + 19]
        if not xs:
            return _view(plan, 'page')
        return min(xs) - 60, min(ys) - 60, max(xs) + 60, max(ys) + 60

    xs = []; ys = []
    pb = plan.get('pageBounds')
    if isinstance(pb, list) and len(pb) == 4:
        xs += [pb[0], pb[2]]; ys += [pb[1], pb[3]]
    for r in (plan.get('bodies') or {}).values():
        if isinstance(r, list) and len(r) == 4:
            xs += [r[0], r[2]]; ys += [r[1], r[3]]
    for pm in (plan.get('pins') or {}).values():
        if isinstance(pm, dict):
            for xy in pm.values():
                if isinstance(xy, list) and len(xy) == 2:
                    xs.append(xy[0]); ys.append(xy[1])
    for w in plan.get('wires', []):
        pts = w.get('pts') or []
        xs += [v for i, v in enumerate(pts) if i % 2 == 0]; ys += [v for i, v in enumerate(pts) if i % 2 == 1]
    for f in plan.get('flags', []):
        if isinstance(f, dict):
            xs += [f.get('x', 0) - 10, f.get('x', 0) + 10]; ys += [f.get('y', 0), f.get('y', 0) + 19]
    if not xs:
        return 0, 0, 100, 100
    pad = 30
    return min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad


def _issue_maps(issues):
    bad = {'BODY': set(), 'PIN': set(), 'WIRE': set(), 'LABEL': set(), 'FLAG': set()}
    for i in issues:
        c = i['code']
        for k in bad:
            if c.startswith(k + '_'):
                p = i['path']
                p = p.split('.', 1)[1] if '.' in p else p
                bad[k].add(p)
    return bad


def render(plan, out_png, out_svg=None, title=None, max_w=2000, view='page'):
    """Render the preview to out_png (+ optional out_svg). Returns stats dict."""
    from PIL import Image, ImageDraw
    from . import frame, plancheck
    issues = frame.frame_issues(plan)
    contract = []
    pb, keepouts, contract = frame.get_contract(plan)
    issues = contract + issues
    from . import textmodel as _textmodel
    text_issues = _textmodel.text_issues(plan)
    issues = issues + text_issues
    text_bad = set()
    for _ti in text_issues:
        _m = re.match(r'labels\\[(\\d+)\\]', _ti.get('path', ''))
        if _m:
            text_bad.add(int(_m.group(1)))
    bad = _issue_maps(issues)
    vx0, vy0, vx1, vy1 = _view(plan, view)
    scale = max_w / float(vx1 - vx0)
    W = int(max_w); H = int((vy1 - vy0) * scale)
    img = Image.new('RGB', (W, H), (252, 253, 250))
    dr = ImageDraw.Draw(img, 'RGBA')

    def X(x):
        return (x - vx0) * scale

    def Y(y):
        return (vy1 - y) * scale

    def rectpx(r):
        return [X(r[0]), Y(r[3]), X(r[2]), Y(r[1])]

    f_small = _font(max(9, min(15, int(9 * scale / 1.5))))
    f_norm = _font(max(10, min(17, int(11 * scale / 1.5))))
    f_big = _font(max(14, min(22, int(22 * scale / 1.5))))
    f_title = _font(max(16, min(28, int(26 * scale / 1.5))))

    # ---- safe content area (pageBounds)
    if pb:
        dr.rectangle(rectpx(pb), fill=(232, 246, 238, 255), outline=(30, 110, 70, 255), width=max(2, int(2 * scale / 2)))
        dr.text((X(pb[0]) + 8, Y(pb[3]) + 6), 'pageBounds 安全内容区 [%s]' % ', '.join('%g' % v for v in pb), font=f_norm, fill=(20, 100, 60, 255))
    else:
        dr.text((20, 16), '！pageBounds 缺失 — PAGE_BOUNDS_MISSING', font=f_big, fill=(190, 30, 30, 255))

    # ---- keepouts
    for k in keepouts or []:
        rp = rectpx(k['rect'])
        dr.rectangle(rp, fill=(255, 205, 205, 150), outline=(200, 30, 30, 255), width=max(2, int(2 * scale / 2)))
        for off in range(int(rp[0]) - int(rp[3]), int(rp[2]), 18):
            dr.line([(off, rp[3]), (off + (rp[3] - rp[1]), rp[1])], fill=(220, 120, 120, 110), width=1)
        dr.text((rp[0] + 8, rp[1] + 6), 'KEEPOUT %s  %s' % (k['id'], k.get('reason', '')), font=f_norm, fill=(170, 20, 20, 255))

    # ---- wires (draw first, under parts)
    net_idx = {}
    for w in plan.get('wires', []):
        pts = w.get('pts') or []
        net = w.get('net')
        c = _fhex(_net_color(net, net_idx.setdefault(str(net), len(net_idx))), 255)
        wid = max(2, int(2.2 * scale / 1.6))
        for k in range(0, len(pts) - 3, 2):
            dr.line([(X(pts[k]), Y(pts[k + 1])), (X(pts[k + 2]), Y(pts[k + 3]))], fill=c, width=wid)
        if net:
            mx = sum(pts[0::2]) / max(1, len(pts[0::2])); my = sum(pts[1::2]) / max(1, len(pts[1::2]))
            dr.text((X(mx) + 3, Y(my) - 14), str(net), font=f_small, fill=c)

    # ---- label auto leads + labels
    pins = plan.get('pins') or {}
    pinrot = plan.get('pinRot') or {}
    for li, lab in enumerate(plan.get('labels', [])):
        xy = (pins.get(lab.get('ref')) or {}).get(lab.get('pin'))
        if not xy:
            continue
        rot = pinrot.get('%s.%s' % (lab.get('ref'), lab.get('pin')), 0)
        _anc, _ = _textmodel.label_anchor(plan, lab)
        a, b = (xy[0], xy[1]), _anc   # v3.21: per-rot measured lead (was frame.label_lead default 30 for ALL rot -> rot0 preview was 20 too long)
        isbad = ('l%d:%s.%s' % (li, lab.get('ref'), lab.get('pin'))) in bad['LABEL']
        c = (210, 20, 20, 255) if isbad else (120, 70, 170, 255)
        # dashed lead
        n = 12
        for j in range(0, n, 2):
            p1 = [a[0] + (b[0] - a[0]) * j / n, a[1] + (b[1] - a[1]) * j / n]
            p2 = [a[0] + (b[0] - a[0]) * (j + 1) / n, a[1] + (b[1] - a[1]) * (j + 1) / n]
            dr.line([(X(p1[0]), Y(p1[1])), (X(p2[0]), Y(p2[1]))], fill=c, width=max(2, int(2.6 * scale / 1.6)))
        dr.ellipse([X(b[0]) - 3, Y(b[1]) - 3, X(b[0]) + 3, Y(b[1]) + 3], fill=c)
        _tb, _ti2 = _textmodel.label_text_box(plan, lab)
        if _tb:
            _tc = (210, 20, 20, 255) if li in text_bad else (120, 70, 170, 220)
            dr.rectangle([X(_tb[0]), Y(_tb[3]), X(_tb[2]), Y(_tb[1])], outline=_tc, width=3 if li in text_bad else 1)
        if _tb:
            # v3.21: draw the REAL net text inside its measured text box (no debug suffix) -- the old
            # 'net [ref.pin]' annotation was longer than the real label and showed fake collisions.
            dr.text((X(_tb[0]) + 2, Y(_tb[3]) - 1), str(lab.get('net')), font=f_small, fill=c)
        else:
            dr.text((X(b[0]) + 5, Y(b[1]) - 16), str(lab.get('net')), font=f_small, fill=c)

    # ---- GND flags
    for fi, f in enumerate(plan.get('flags', [])):
        if not isinstance(f, dict):
            continue
        r = frame.flag_rect(f['x'], f['y'])
        isbad = ('f%d' % fi) in bad['FLAG']
        dr.rectangle(rectpx(r), fill=(230, 245, 230, 255), outline=(190, 20, 20, 255) if isbad else (40, 120, 60, 255), width=4 if isbad else 2)
        dr.line([(X(f['x'] - 6), Y(f['y'] + 7)), (X(f['x'] + 6), Y(f['y'] + 7))], fill=(40, 120, 60, 255), width=2)
        dr.line([(X(f['x'] - 4), Y(f['y'] + 11)), (X(f['x'] + 4), Y(f['y'] + 11))], fill=(40, 120, 60, 255), width=2)
        dr.text((X(f['x'] + 12), Y(f['y'] + 15)), 'GND flag #%d' % fi, font=f_small, fill=(40, 100, 60, 255))

    # ---- parts: bodies, designators, pins
    for ref, r in (plan.get('bodies') or {}).items():
        if not (isinstance(r, list) and len(r) == 4):
            continue
        isbad = ref in bad['BODY']
        dr.rectangle(rectpx(r), fill=(255, 245, 245, 255) if isbad else (244, 244, 236, 255),
                     outline=(210, 20, 20, 255) if isbad else (110, 110, 100, 255), width=5 if isbad else 2)
        cx = X((r[0] + r[2]) / 2.0); cy = Y((r[1] + r[3]) / 2.0)
        dr.text((cx, cy - 8), ref, font=f_norm, fill=(190, 20, 20, 255) if isbad else (40, 40, 40, 255), anchor='mm')
    for ref, pm in pins.items():
        if not isinstance(pm, dict):
            continue
        for pn, xy in pm.items():
            if not (isinstance(xy, list) and len(xy) == 2):
                continue
            rot = pinrot.get('%s.%s' % (ref, pn), 0)
            pr = frame.pin_rect((xy[0], xy[1]), rot)
            isbad = ('%s.%s' % (ref, pn)) in bad['PIN']
            dr.rectangle(rectpx(pr), fill=(255, 225, 225, 200) if isbad else (215, 225, 240, 255),
                         outline=(210, 20, 20, 255) if isbad else (80, 100, 150, 255), width=4 if isbad else 1)
            dr.ellipse([X(xy[0]) - 4, Y(xy[1]) - 4, X(xy[0]) + 4, Y(xy[1]) + 4], fill=(40, 60, 120, 255))
            dr.text((X(xy[0]) + 5, Y(xy[1]) + 4), str(pn), font=f_small, fill=(50, 60, 90, 255))

    # ---- header / footer
    hdr = '%s  ·  plan preview (OFFLINE)  planHash=%s' % (title or plan.get('title') or plan.get('board') or 'plan', str(plan.get('meta', {}).get('planHash', ''))[:16])
    dr.rectangle([0, 0, W, 42], fill=(250, 250, 245, 255))
    dr.text((14, 8), hdr, font=f_title, fill=(20, 20, 20, 255))
    foot = 'frame issues=%d  keepouts=%d  preview only — not an EDA screenshot; SIMULATION_VALID ≠ REAL_EDA_PASS' % (len(issues), len(keepouts or []))
    dr.rectangle([0, H - 30, W, H], fill=(250, 245, 230, 255))
    dr.text((14, H - 26), foot, font=f_norm, fill=(120, 60, 10, 255))

    os.makedirs(os.path.dirname(os.path.abspath(out_png)) or '.', exist_ok=True)
    img.save(out_png)

    if out_svg:
        _write_svg(plan, out_svg, vx0, vy0, vx1, vy1, issues, bad, pb, keepouts, title)
    return {'png': os.path.abspath(out_png), 'svg': os.path.abspath(out_svg) if out_svg else None,
            'width': W, 'height': H, 'scale': scale, 'frameIssues': len(issues), 'issuesByCode': _codes(issues),
            'highlight': {k: sorted(v) for k, v in bad.items() if v}, 'view': [vx0, vy0, vx1, vy1]}


def _codes(issues):
    out = []
    for i in issues:
        if i['code'] not in out:
            out.append(i['code'])
    return out


def _write_svg(plan, out_svg, vx0, vy0, vx1, vy1, issues, bad, pb, keepouts, title):
    """Simple vector preview (same content as the PNG, no raster)."""
    from . import frame as _fr
    W = 1600
    scale = W / float(vx1 - vx0)
    H = (vy1 - vy0) * scale

    def X(x):
        return (x - vx0) * scale

    def Y(y):
        return (vy1 - y) * scale

    def esc(s):
        return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

    o = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (W, int(H), W, int(H)),
         '<rect width="100%" height="100%" fill="#fcfdfa"/>']
    o.append('<text x="12" y="24" font-family="Microsoft YaHei,Arial" font-size="19">%s  ·  plan preview (OFFLINE)  planHash=%s</text>' % (
        esc(title or plan.get('title') or ''), esc(str(plan.get('meta', {}).get('planHash', ''))[:16])))
    if pb:
        o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#e8f6ee" stroke="#1e6e46" stroke-width="2"/>' % (
            X(pb[0]), Y(pb[3]), (pb[2] - pb[0]) * scale, (pb[3] - pb[1]) * scale))
        o.append('<text x="%.1f" y="%.1f" font-size="12" fill="#14643c">pageBounds 安全内容区</text>' % (X(pb[0]) + 6, Y(pb[3]) + 16))
    for k in keepouts or []:
        r = k['rect']
        o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#ffcccc" fill-opacity="0.55" stroke="#c81e1e" stroke-width="2"/>' % (
            X(r[0]), Y(r[3]), (r[2] - r[0]) * scale, (r[3] - r[1]) * scale))
        o.append('<text x="%.1f" y="%.1f" font-size="13" font-weight="bold" fill="#a51e1e">KEEPOUT %s</text>' % (X(r[0]) + 6, Y(r[3]) + 18, esc(k['id'])))
    for w in plan.get('wires', []):
        pts = w.get('pts') or []
        ps = ' '.join('%.1f,%.1f' % (X(pts[i]), Y(pts[i + 1])) for i in range(0, len(pts) - 1, 2))
        o.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="2.2"/>' % (ps, '#777777' if not w.get('net') else '#1565c0'))
    pins = plan.get('pins') or {}
    for li, lab in enumerate(plan.get('labels', [])):
        xy = (pins.get(lab.get('ref')) or {}).get(lab.get('pin'))
        if not xy:
            continue
        a, b = _fr.label_lead((xy[0], xy[1]), (plan.get('pinRot') or {}).get('%s.%s' % (lab.get('ref'), lab.get('pin')), 0))
        o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#7a46aa" stroke-width="2" stroke-dasharray="5 4"/>' % (X(a[0]), Y(a[1]), X(b[0]), Y(b[1])))
        o.append('<circle cx="%.1f" cy="%.1f" r="2.5" fill="#7a46aa"/>' % (X(b[0]), Y(b[1])))
        o.append('<text x="%.1f" y="%.1f" font-size="11" fill="#5a2f8a">%s</text>' % (X(b[0]) + 5, Y(b[1]) - 5, esc(lab.get('net'))))
    for fi, f in enumerate(plan.get('flags', [])):
        if not isinstance(f, dict):
            continue
        r = _fr.flag_rect(f['x'], f['y'])
        o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#e6f5e7" stroke="#28783c" stroke-width="1.5"/>' % (X(r[0]), Y(r[3]), (r[2] - r[0]) * scale, (r[3] - r[1]) * scale))
    for ref, r in (plan.get('bodies') or {}).items():
        if not (isinstance(r, list) and len(r) == 4):
            continue
        badb = ref in bad['BODY']
        o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#fff5f5" stroke="%s" stroke-width="%s"/>' % (
            X(r[0]), Y(r[3]), (r[2] - r[0]) * scale, (r[3] - r[1]) * scale, '#d21414' if badb else '#6e6e64', 4 if badb else 1.6))
        o.append('<text x="%.1f" y="%.1f" font-size="12" text-anchor="middle" font-weight="bold">%s</text>' % (X((r[0] + r[2]) / 2), Y((r[1] + r[3]) / 2) + 4, esc(ref)))
    for ref, pm in pins.items():
        if not isinstance(pm, dict):
            continue
        for pn, xy in pm.items():
            if not (isinstance(xy, list) and len(xy) == 2):
                continue
            badp = ('%s.%s' % (ref, pn)) in bad['PIN']
            o.append('<circle cx="%.1f" cy="%.1f" r="2.6" fill="%s"/>' % (X(xy[0]), Y(xy[1]), '#d21414' if badp else '#28406e'))
    o.append('<text x="12" y="%.1f" font-family="Microsoft YaHei,Arial" font-size="12" fill="#7a4a0a">frame issues=%d · preview only (OFFLINE) — not an EDA screenshot</text>' % (H - 8, len(issues)))
    o.append('</svg>')
    os.makedirs(os.path.dirname(os.path.abspath(out_svg)) or '.', exist_ok=True)
    with open(out_svg, 'w', encoding='utf-8') as f:
        f.write('\n'.join(o))
