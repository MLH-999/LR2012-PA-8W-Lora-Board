#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""frame_tool.py — v3.2 read-only frame / title-block geometry evidence (OFFLINE / READ-ONLY).

Commands:
  python frame_tool.py inspect --session <id> --out frame-evidence.json
        Read-only probe of the currently-open page: project/page identity, sheet (drawing frame)
        component, `sch_Primitive.getPrimitivesBBox([sheetId])`, and the page's titleBlockData.
        NEVER writes to the page.  If the title-block rectangle cannot be obtained from the official
        API / page primitives -> status FRAME_GEOMETRY_UNVERIFIED, exit 3 (BLOCKED).  The LLM must
        NOT guess pageBounds / keepouts from an A4 template.

  python frame_tool.py derive --from-snapshot probe.json --out frame-evidence.json
        Re-derive the evidence/verdict from a saved raw probe (no EDA contact).

  python frame_tool.py fixture --out fixtures/frame/frame-A4-test.json
        Write the DOCUMENTED TEST FIXTURE (evidenceLevel=TEST_FIXTURE; synthetic title-block rect,
        not a claim about any real page).  Used by examples/tests only.
"""
import argparse
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

EVIDENCE_SCHEMA = 'frame-evidence/1'

# Read-only probe (no create / modify / delete / save calls anywhere).
PROBE_JS = r'''
var out = {at: new Date().toISOString(), reads: [], errors: []};
function T(name, fn){ return (async function(){ try { var v = await fn(); out.reads.push({method:name, ok:true}); return v; } catch(e){ out.errors.push({method:name, err:String(e && e.message || e).slice(0,160)}); return null; } })(); }
var pi = await T('dmt_Project.getCurrentProjectInfo', async function(){ return await eda.dmt_Project.getCurrentProjectInfo(); });
var pg = await T('dmt_Schematic.getCurrentSchematicPageInfo', async function(){ return await eda.dmt_Schematic.getCurrentSchematicPageInfo(); });
out.project = pi ? {uuid:String(pi.uuid||''), name:String(pi.friendlyName||pi.name||'')} : null;
out.page = pg ? {uuid:String(pg.uuid||''), name:String(pg.name||''), parentSchematicUuid:String(pg.parentSchematicUuid||''), showTitleBlock:pg.showTitleBlock===true} : null;
var tb = (pg && pg.titleBlockData) || {};
var tbOut = {}; for (var k in tb) { var v = tb[k]; tbOut[k] = (v && typeof v === 'object') ? v.value : v; }
out.titleBlockData = tbOut;
var cs = await T('sch_PrimitiveComponent.getAll', async function(){ return (await eda.sch_PrimitiveComponent.getAll()) || []; });
var sheets = [];
if (cs) { for (var i=0;i<cs.length;i++){ var c = cs[i]; if (String(c.componentType||'') === 'sheet') { sheets.push({primitiveId:String(c.primitiveId||''), x:c.x, y:c.y, rotation:c.rotation, symbol:c.symbol, component:c.component, otherProperty:c.otherProperty}); } } }
out.sheets = sheets;
out.sheetCount = sheets.length;
if (sheets.length) {
  var b = await T('sch_Primitive.getPrimitivesBBox', async function(){ return await eda.sch_Primitive.getPrimitivesBBox(sheets.map(function(s){ return s.primitiveId; })); });
  out.sheetBBox = b || null;
  // the title block is part of the sheet (drawing) symbol: try to read the symbol's own geometry
  try { var sym = (typeof sheets[0].symbol === 'string') ? JSON.parse(sheets[0].symbol) : sheets[0].symbol; if (sym && sym.uuid) { out.sheetSymbol = {uuid:String(sym.uuid||''), libraryUuid:String(sym.libraryUuid||''), name:String(sym.name||'')}; } } catch(e){}
  if (out.sheetSymbol && out.sheetSymbol.uuid) {
    var g = await T('lib_Symbol.getGeometry(sheetSymbol)', async function(){ return await eda.lib_Symbol.getGeometry(out.sheetSymbol.uuid, out.sheetSymbol.libraryUuid); });
    out.symbolGeometry = g ? g : null;
  }
}
try { var rects = await eda.sch_PrimitiveRectangle.getAll() || []; out.rectCount = rects.length; } catch(e){ out.errors.push({method:'sch_PrimitiveRectangle.getAll', err:String(e && e.message || e).slice(0,120)}); }
try { var texts = await eda.sch_PrimitiveText.getAll() || []; out.textCount = texts.length; } catch(e){}
return out;
'''


def _load(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def _save(p, obj):
    os.makedirs(os.path.dirname(os.path.abspath(p)) or '.', exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write('\n')


def derive(raw, source='frame_tool.inspect'):
    """Derive an evidence document from a raw read-only probe. Does NOT guess anything."""
    raw = raw or {}
    proj = raw.get('project') or {}
    page = raw.get('page') or {}
    tb = raw.get('titleBlockData') or {}
    sheet = (raw.get('sheets') or [None])[0]
    bbox = raw.get('sheetBBox')
    ev = {
        'schema': EVIDENCE_SCHEMA,
        'generatedAt': raw.get('at') or '',
        'source': source,
        'readOnly': True, 'writes': 0,
        'identity': {'projectUuid': proj.get('uuid', ''), 'projectName': proj.get('name', ''),
                     'pageUuid': page.get('uuid', ''), 'pageName': page.get('name', ''),
                     'parentSchematicUuid': page.get('parentSchematicUuid', '')},
        'observed': {
            'sheetCount': raw.get('sheetCount'),
            'sheetSymbol': raw.get('sheetSymbol'),
            'sheetBBox': bbox,
            'titleBlockConfig': {k: tb.get(k) for k in ('Size', 'Width', 'Height', 'Border', 'Blade Width', 'Title Block Position', 'Title Block', 'Page Size', 'showTitleBlock') if k in tb},
            'showTitleBlock': page.get('showTitleBlock'),
            'rectPrimitiveCount': raw.get('rectCount'),
        },
        'rawProbeFileHint': 'save the probe output as raw evidence and pass it to `frame_tool.py derive` for reproduction',
        'problems': [],
    }
    if not ev['identity']['projectUuid'] or not ev['identity']['pageUuid']:
        ev['status'] = 'FRAME_GEOMETRY_UNVERIFIED'
        ev['blocked'] = True
        ev['code'] = 'FRAME_GEOMETRY_UNVERIFIED'
        ev['reason'] = 'PAGE_IDENTITY_UNREADABLE'
        ev['problems'].append('projectUuid/pageUuid could not be read from the open page')
        return ev
    # A verified derivation is only possible if the raw evidence contains an explicit title-block rectangle
    # read from the page (e.g. a future official API) AND an explicit safe-content rectangle.  We never compute
    # them from an A4 template or from assumptions.
    tb_rect = raw.get('titleBlockRect')
    if not (isinstance(tb_rect, list) and len(tb_rect) == 4 and all(isinstance(v, (int, float)) for v in tb_rect)):
        ev['status'] = 'FRAME_GEOMETRY_UNVERIFIED'
        ev['blocked'] = True
        ev['code'] = 'FRAME_GEOMETRY_UNVERIFIED'
        ev['reason'] = 'TITLE_BLOCK_RECT_UNAVAILABLE_FROM_API'
        ev['problems'].append('title-block rectangle not exposed by the official API / page primitives; '
                              'sheet bbox covers the whole frame (incl. title block) so pageBounds/keepouts cannot be derived safely')
        ev['attempts'] = [
            {'method': 'dmt_Schematic.getCurrentSchematicPageInfo().titleBlockData', 'result': 'config only (Border/Blade Width/Title Block Position/Size); no rectangle coordinates'},
            {'method': 'sch_Primitive.getPrimitivesBBox([sheetId])', 'result': 'whole-frame bbox only: %r' % (bbox,)},
            {'method': 'lib_Symbol.getGeometry(sheet symbol)', 'result': 'undefined for the system drawing symbol' if raw.get('symbolGeometry') is None else 'geometry returned'},
            {'method': 'sch_PrimitiveRectangle.getAll()', 'result': 'rectCount=%r (frame/title block are part of the sheet symbol, not page rectangles)' % raw.get('rectCount')},
        ]
        ev['planFieldsProduced'] = None
        ev['note'] = ('BLOCKED: do not guess pageBounds / keepouts for this page. Either obtain an official title-block '
                      'rectangle (then derive again with raw evidence) or use the documented TEST fixture only for tests.')
        return ev
    # verified path (requires explicit, evidence-backed rectangles in the raw probe)
    pb = raw.get('pageBounds')
    keepouts = raw.get('keepouts')
    if not (isinstance(pb, list) and len(pb) == 4 and isinstance(keepouts, list)):
        ev['status'] = 'FRAME_GEOMETRY_UNVERIFIED'
        ev['blocked'] = True
        ev['code'] = 'FRAME_GEOMETRY_UNVERIFIED'
        ev['reason'] = 'SAFE_AREA_OR_KEEPOUTS_NOT_IN_EVIDENCE'
        ev['planFieldsProduced'] = None
        return ev
    ev['status'] = 'FRAME_GEOMETRY_VERIFIED'
    ev['blocked'] = False
    ev['planFieldsProduced'] = {
        'pageBounds': pb, 'keepouts': keepouts, 'frameVerified': True,
        'frameEvidence': {'projectUuid': ev['identity']['projectUuid'], 'pageUuid': ev['identity']['pageUuid'],
                          'source': ev['source'], 'evidenceLevel': 'REAL_READONLY_PROBE',
                          'inspectedAt': ev['generatedAt'], 'extraKeepoutsChecked': raw.get('extraKeepoutsChecked') is True},
    }
    return ev


# =====================================================================================
# v3.6: automatic REAL measurement of the title-block keepout from the page PNG export.
# LCEDA 4.1.128's official API gives the sheet bbox + titleBlockData config but NOT the
# title-block rectangle.  The editor's own PNG export draws the outer frame and the
# title-block outline in red -> measure them in pixels and map linearly onto the official
# sheet bbox.  No template, no guessing by the model.
# =====================================================================================
PROBE_PNG_JS = r"""
var out={};
try{ var f=await eda.sch_ManufactureData.getPngFile('page.png',{width:2200}); if(f){ var ab=await f.arrayBuffer(); var b=new Uint8Array(ab); var s=''; var CH=32768; for(var i=0;i<b.length;i+=CH){ s+=String.fromCharCode.apply(null,b.subarray(i,Math.min(i+CH,b.length))); } out.b64=btoa(s); out.size=ab.byteLength; out.type=String(f.type||''); } else { out.none=true; } }catch(e){ out.e=String(e&&e.message||e).slice(0,200); }
return out;
"""


def measure_from_png(png_path):
    """Detect outer frame + full title-block outline (red lines) in an exported page PNG.

    v3.15: adaptive detection (no fixed relative thresholds tuned on A4): the title block is the
    lower-right rectangle bounded by right/bottom page frames and a long, right-aligned red
    horizontal top border + a left vertical border.  The result is CHECKED for plausibility
    (area/size); implausible -> ok=False -> caller reports FRAME_GEOMETRY_UNVERIFIED (never VERIFIED).
    """
    try:
        from PIL import Image
        import numpy as np
    except Exception as e:  # noqa: BLE001
        return {'ok': False, 'reason': 'PIL_OR_NUMPY_UNAVAILABLE: %s' % str(e)[:120]}
    try:
        im = Image.open(png_path).convert('RGB')
        W, H = im.size
        a = np.asarray(im).astype(int)
        r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
        red = (r > 120) & (r - g > 50) & (r - b > 50)
    except Exception as e:  # noqa: BLE001
        return {'ok': False, 'reason': 'PNG_READ_FAILED: %s' % str(e)[:120]}
    rows = red.sum(axis=1); cols = red.sum(axis=0)
    hr = [i for i in range(H) if rows[i] > 0.45 * W]
    vc = [i for i in range(W) if cols[i] > 0.45 * H]
    if len(hr) < 2 or len(vc) < 2:
        return {'ok': False, 'reason': 'OUTER_FRAME_NOT_DETECTED (long red rows=%d cols=%d)' % (len(hr), len(vc))}

    def groups(v):
        out = []; cur = [v[0]]
        for x in v[1:]:
            if x - cur[-1] <= 2:
                cur.append(x)
            else:
                out.append((cur[0], cur[-1])); cur = [x]
        out.append((cur[0], cur[-1])); return out
    hg = groups(hr); vg = groups(vc)
    ox0, ox1 = vg[0][0], vg[-1][1]; oy0, oy1 = hg[0][0], hg[-1][1]
    # ---- title block: lower-right area; find rows whose LONGEST red run is right-aligned to ox1
    y_lo = oy0 + int(0.45 * (oy1 - oy0)); x_lo = ox0 + int(0.20 * (ox1 - ox0))
    region = red[y_lo:oy1 + 1, x_lo:ox1 + 1]
    rh, rw = region.shape

    def longest_run(row):
        best = (0, 0, 0); cur = 0; st = 0
        for i in range(len(row)):
            if row[i]:
                if cur == 0:
                    st = i
                cur += 1
                if cur > best[0]:
                    best = (cur, st, i)
            else:
                cur = 0
        return best
    cands = []
    for i in range(rh):
        ln, a0, a1 = longest_run(region[i])
        if ln >= 0.18 * W and abs((x_lo + a1) - ox1) <= 0.05 * W:
            cands.append((y_lo + i, ln, x_lo + a0, x_lo + a1))
    if not cands:
        return {'ok': False, 'reason': 'TITLE_BLOCK_TOP_BORDER_NOT_DETECTED'}
    tb_top, ln, tb_left, tb_right = cands[0]
    # left vertical border of the title block: red column at tb_left spanning from tb_top to oy1
    col = red[tb_top:oy1 + 1, max(0, tb_left - 2):min(W, tb_left + 3)].any(axis=1)
    vfrac = float(col.mean()) if col.size else 0.0
    if vfrac < 0.7:
        return {'ok': False, 'reason': 'TITLE_BLOCK_LEFT_BORDER_NOT_CONFIRMED (vertical coverage %.2f at x=%d)' % (vfrac, tb_left)}
    tb = {'x': [tb_left, ox1], 'y': [tb_top, oy1]}
    tw = ox1 - tb_left; th = oy1 - tb_top
    page_area = float((ox1 - ox0) * (oy1 - oy0))
    warnings = []
    if tw < 0.20 * W or th < 0.05 * H or (tw * th) < 0.02 * page_area:
        return {'ok': False, 'reason': 'TITLE_BLOCK_IMPLAUSIBLE size %dx%d px (%.1f%% x %.1f%% of page, area %.2f%%) -> refusing to mark VERIFIED' % (
            tw, th, 100.0 * tw / W, 100.0 * th / H, 100.0 * tw * th / page_area), 'pixel': tb}
    if th > 0.45 * H:
        warnings.append('title block taller than 45% of page height (%.0f%%) - check' % (100.0 * th / H))
    return {'ok': True, 'exportPixelSize': [W, H], 'outerFramePixel': {'x': [ox0, ox1], 'y': [oy0, oy1]},
            'titleBlockOutlinePixel': tb, 'titleBlockVerticalCoverage': round(vfrac, 3),
            'detectedRows': [tb_top], 'detectedCols': [tb_left], 'warnings': warnings}


def measure_to_logical(meas, sheet_bbox, margin=20.0):
    """Map pixel boxes to logical sheet coordinates using the official sheet bbox.

    v3.15: the EDA schematic API y axis grows UP (origin bottom-left) while PNG pixels grow down.
    Evidence: rc9 real export of USB5V_TO_12V_BOOST_RC9_TEST shows plan parts at y 35..310 of 825
    rendered at the BOTTOM of the page.  So: y_api = sheet_y1 - (py - outer_y0) * sheet_h / outer_h.
    """
    if not meas or not meas.get('ok'):
        return {'ok': False, 'reason': (meas or {}).get('reason', 'NO_MEASUREMENT')}
    sx0, sy0, sx1, sy1 = [float(v) for v in sheet_bbox]
    ox0, ox1 = meas['outerFramePixel']['x']; oy0, oy1 = meas['outerFramePixel']['y']
    tx0, tx1 = meas['titleBlockOutlinePixel']['x']; ty0, ty1 = meas['titleBlockOutlinePixel']['y']

    def lx(px):
        return round(sx0 + (px - ox0) * (sx1 - sx0) / float(ox1 - ox0), 1)

    def ly(py):
        return round(sy1 - (py - oy0) * (sy1 - sy0) / float(oy1 - oy0), 1)

    # pixel box top ty0 / bottom ty1 -> API y: bottom pixel = low y, top pixel = high y
    tb = [lx(tx0), ly(ty1), lx(tx1), ly(ty0)]
    pb = [sx0 + margin, sy0 + margin, sx1 - margin, sy1 - margin]
    return {'ok': True, 'titleBlockRectLogical': tb, 'pageBounds': pb,
            'method': 'red-outline pixel measurement of the page PNG export, mapped linearly to the official sheetBBox; y-axis FLIPPED (EDA API y-up, origin bottom-left); pageBounds = sheetBBox shrunk by %g' % margin,
            'map': 'x_api = sx0 + (px-ox0)*(sx1-sx0)/(ox1-ox0) ; y_api = sy1 - (py-oy0)*(sy1-sy0)/(oy1-oy0)',
            'yAxis': 'EDA API y grows UP; PNG pixel y grows down'}


def apply_measurement_to_raw(raw, png_path, sheet_bbox):
    """Measure + fill the raw-probe dict used by derive(); returns (raw, measurement or None)."""
    if isinstance(sheet_bbox, dict):
        sheet_bbox = [sheet_bbox.get('minX'), sheet_bbox.get('minY'), sheet_bbox.get('maxX'), sheet_bbox.get('maxY')]
    meas = measure_from_png(png_path)
    if not meas.get('ok'):
        return raw, {'ok': False, 'reason': meas.get('reason'), 'exportPixelSize': meas.get('exportPixelSize')}
    lg = measure_to_logical(meas, sheet_bbox)
    if not lg.get('ok'):
        return raw, {'ok': False, 'reason': lg.get('reason')}
    raw = dict(raw)
    raw['titleBlockRect'] = lg['titleBlockRectLogical']
    raw['pageBounds'] = lg['pageBounds']
    raw['keepouts'] = [{'id': 'TITLE_BLOCK', 'rect': lg['titleBlockRectLogical'],
                        'reason': '本页实测标题栏（导出 PNG 红色外框像素测量 → 官方 sheetBBox 映射）'}]
    raw['extraKeepoutsChecked'] = True
    measurement = {'exportPixelSize': meas['exportPixelSize'], 'outerFramePixel': meas['outerFramePixel'],
                   'titleBlockOutlinePixel': meas['titleBlockOutlinePixel'], 'sheetBBoxOfficial': [float(v) for v in sheet_bbox],
                   'titleBlockRectLogical': lg['titleBlockRectLogical'], 'pageBoundsLogical': lg['pageBounds'],
                   'method': lg.get('method'), 'map': lg.get('map'), 'yAxis': lg.get('yAxis'), 'exportPng': os.path.basename(png_path) if png_path else None,
                   'verifiedOnRealPage': True, 'extraKeepoutsChecked': True}
    return raw, measurement


def _make_eda(a):
    from lib.eda import Eda
    cfg = {}
    try:
        cfg = _load(os.path.join(HERE, 'config.json'))
    except Exception:
        pass
    cli = a.cli or os.environ.get('LCEDA_CLI') or cfg.get('cli')
    sess = a.session or os.environ.get('LCEDA_SESSION') or cfg.get('sessionId')
    if not cli:
        raise SystemExit('CLI_USAGE: --cli or LCEDA_CLI or config.json.cli is required for real frame inspect')
    eda = Eda(cli, session=sess or None)
    eda.resolve_session()
    return eda


def cmd_inspect(a):
    eda = _make_eda(a)
    try:
        raw, dt = eda.invoke(PROBE_JS, timeout=a.timeout, label='frame_inspect')
    except Exception as e:  # noqa: BLE001
        print(json.dumps({'ok': False, 'code': 'FRAME_GEOMETRY_UNVERIFIED', 'reason': 'EDA_PROBE_FAILED', 'error': str(e)[:300]}, ensure_ascii=False))
        return 3
    raw = raw or {}
    if a.raw_out:
        _save(a.raw_out, raw)
    ev = derive(raw, source='frame_tool.inspect (read-only probe of the open page)')
    ev['probeSeconds'] = round(dt, 2)
    # ---- v3.6: if the API did not give the title-block rectangle -> AUTO-MEASURE from the page PNG export
    if ev['status'] != 'FRAME_GEOMETRY_VERIFIED' and raw.get('sheetBBox') and not a.no_measure:
        png_out = a.png_out or ((os.path.splitext(a.out)[0] + '-page.png') if a.out else os.path.join(os.getcwd(), 'frame-page.png'))
        meas = {'ok': False, 'reason': 'not attempted'}
        try:
            pv, pdt = eda.invoke(PROBE_PNG_JS, timeout=a.timeout, label='frame_measure_png')
            if isinstance(pv, dict) and pv.get('b64'):
                import base64
                with open(png_out, 'wb') as f:
                    f.write(base64.b64decode(pv['b64']))
                raw2, m = apply_measurement_to_raw(raw, png_out, raw['sheetBBox'])
                if m and m.get('titleBlockRectLogical'):
                    ev2 = derive(raw2, source='frame_tool.inspect + v3.6 REAL page PNG measurement')
                    ev2['probeSeconds'] = round(dt, 2)
                    ev2['evidenceLevel'] = 'REAL_PAGE_PNG_MEASUREMENT'
                    ev2['verifiedOnRealPage'] = True
                    ev2['measurement'] = m
                    ev2['measurementPng'] = png_out
                    ev2['rawProbe'] = a.raw_out or None
                    if ev2.get('planFieldsProduced') and ev2['planFieldsProduced'].get('frameEvidence'):
                        fe = ev2['planFieldsProduced']['frameEvidence']
                        fe['evidenceLevel'] = 'REAL_PAGE_PNG_MEASUREMENT'
                        fe['verifiedOnRealPage'] = True
                        fe['source'] = 'frame_tool.inspect v3.6 (READ-ONLY probe + real page PNG pixel measurement)'
                        fe['measurement'] = m
                    ev = ev2
                    meas = m
                else:
                    meas = m or {'ok': False, 'reason': 'measure failed'}
            else:
                meas = {'ok': False, 'reason': (pv or {}).get('e') or 'png export returned no data'}
        except Exception as e:  # noqa: BLE001
            meas = {'ok': False, 'reason': 'PNG_EXPORT_FAILED: ' + str(e)[:160]}
        ev['measurementAttempt'] = meas
        if not ev.get('measurement'):
            ev['status'] = 'FRAME_GEOMETRY_UNVERIFIED'
            ev['blocked'] = True
            ev['code'] = 'FRAME_GEOMETRY_UNVERIFIED'
            ev['reason'] = 'MEASUREMENT_FAILED: ' + str((meas or {}).get('reason'))[:160]
            ev['planFieldsProduced'] = None
    if a.out:
        _save(a.out, ev)
    print(json.dumps({k: ev.get(k) for k in ('schema', 'status', 'blocked', 'code', 'reason', 'evidenceLevel', 'identity', 'observed', 'problems', 'measurement', 'planFieldsProduced')}, ensure_ascii=False, indent=1))
    return 0 if ev['status'] == 'FRAME_GEOMETRY_VERIFIED' else 3


def cmd_measure(a):
    """Offline: measure a saved page PNG + official sheet bbox -> title-block rect / pageBounds (no EDA)."""
    png = a.png
    sb = [float(v) for v in a.sheet_bbox.replace(',', ' ').split()]
    meas = measure_from_png(png)
    out = {'ok': False, 'png': png, 'sheetBBox': sb, 'pixel': meas}
    if meas.get('ok') and len(sb) == 4:
        lg = measure_to_logical(meas, sb)
        out.update(lg); out['ok'] = bool(lg.get('ok'))
    if a.out:
        _save(a.out, out)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out.get('ok') else 2


def cmd_derive(a):
    raw = _load(a.from_snapshot)
    ev = derive(raw, source='frame_tool.derive (from saved raw probe %s)' % os.path.basename(a.from_snapshot))
    if a.out:
        _save(a.out, ev)
    print(json.dumps({k: ev.get(k) for k in ('schema', 'status', 'blocked', 'code', 'reason', 'identity', 'observed', 'problems', 'planFieldsProduced')}, ensure_ascii=False, indent=1))
    return 0 if ev['status'] == 'FRAME_GEOMETRY_VERIFIED' else 3


TEST_FIXTURE = {
    'schema': 'frame-fixture/1',
    'id': 'TEST_FRAME_A4_V1',
    'evidenceLevel': 'TEST_FIXTURE',
    'provenance': {
        'note': 'SYNTHETIC TEST FIXTURE — NOT a claim about any real EDA page / A4 template.',
        'outer': [0, 0, 1655, 1170],
        'basis': 'outer size 1655x1170 recorded from a read-only probe of a real page sheet symbol; the border margin (12) and the title-block rectangle are DOCUMENTED FIXTURE VALUES chosen for tests/examples only.',
        'verifiedOnRealPage': False,
    },
    'outer': [0, 0, 1655, 1170],
    'pageBounds': [12, 12, 1643, 1158],
    'keepouts': [
        {'id': 'TITLE_BLOCK', 'rect': [1243, 1008, 1643, 1158], 'reason': '右下角标题栏禁放（TEST_FIXTURE，非真实页测量值）'},
    ],
    'frameVerified': True,
    'extraKeepoutsChecked': True,
}


def cmd_fixture(a):
    fx = copy.deepcopy(TEST_FIXTURE)
    fx['fixtureFile'] = os.path.basename(a.out)
    _save(a.out, fx)
    print(json.dumps({'ok': True, 'fixture': os.path.abspath(a.out), 'id': fx['id'], 'evidenceLevel': fx['evidenceLevel'],
                      'pageBounds': fx['pageBounds'], 'keepouts': fx['keepouts']}, ensure_ascii=False, indent=1))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description='frame_tool v3.6 — read-only frame / title-block geometry evidence (+ auto PNG measurement)')
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('inspect', help='read-only probe of the open page for frame + title-block geometry')
    p.add_argument('--session', default=None); p.add_argument('--cli', default=None)
    p.add_argument('--out', default=None, help='write frame evidence JSON'); p.add_argument('--raw-out', default=None)
    p.add_argument('--png-out', default=None, help='where to save the page PNG export used for the measurement')
    p.add_argument('--no-measure', action='store_true', help='API probe only; do not auto-measure from the page PNG')
    p.add_argument('--timeout', type=int, default=90)
    p.set_defaults(fn=cmd_inspect)
    p = sub.add_parser('measure', help='offline: measure a saved page PNG against the official sheet bbox')
    p.add_argument('--png', required=True); p.add_argument('--sheet-bbox', required=True, help='x0 y0 x1 y1 (official sheetBBox)')
    p.add_argument('--out', default=None)
    p.set_defaults(fn=cmd_measure)
    p = sub.add_parser('derive', help='derive evidence/verdict from a saved raw probe (no EDA contact)')
    p.add_argument('--from-snapshot', required=True); p.add_argument('--out', default=None)
    p.set_defaults(fn=cmd_derive)
    p = sub.add_parser('fixture', help='write the documented TEST frame fixture (evidenceLevel=TEST_FIXTURE)')
    p.add_argument('--out', required=True)
    p.set_defaults(fn=cmd_fixture)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == '__main__':
    sys.exit(main())
