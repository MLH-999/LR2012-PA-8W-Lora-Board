# -*- coding: utf-8 -*-
"""plancheck.py — machine-readable plan validation for the v3.1 generic entry.

Every issue is a dict:
    {'code': 'PART_REF_DUPLICATE', 'path': 'parts[3].ref', 'message': '...', 'fix': '...'}

`validate_plan(plan)` returns (issues, stats). `issues == []` means the plan is valid
(schema + consistency + geometry + connectivity simulation + planHash + blocked policy).
"""
import math
import hashlib
import json
import re

from . import offline

PLAN_SCHEMA = 'schematic-plan/1'
REQUIRED_TOP = ['schema', 'board', 'title', 'projectUuid', 'boardName', 'schematicName', 'pageName', 'pageUuid',
                'blocks', 'parts', 'wires', 'flags', 'labels', 'targetNetlist', 'nc', 'pins', 'bodies', 'pinRot',
                'batches', 'meta']
REQUIRED_META = ['schema', 'board', 'planHash']
REQUIRED_PART = ['ref', 'lcsc', 'value', 'x', 'y', 'rot', 'block']
ROTS = (0, 90, 180, 270)
PIN_RE = re.compile(r'^[A-Za-z][A-Za-z0-9_]*\.[A-Za-z0-9_]+$')
REF_RE = re.compile(r'^[A-Za-z][A-Za-z0-9_]*$')
# v3.25: designator = standard prefix letters + numeric suffix (R1, C3, U2, BT1, TP1 ...)
DESIGNATOR_RE = re.compile(r'^([A-Za-z]+)([0-9]+)$')
STANDARD_DESIGNATOR_PREFIXES = ('BT', 'TP', 'LED', 'SW', 'FB', 'RN', 'RP', 'RV', 'VR', 'R', 'C', 'D', 'U', 'Q', 'J', 'F', 'L', 'X', 'Y', 'K', 'S', 'M')

def designator_problem(ref):
    """Return (code, message) if ref is NOT a standard designator, else None."""
    m = DESIGNATOR_RE.match(str(ref or ''))
    if not m:
        return ('DESIGNATOR_NONSTANDARD', 'designator %r is not <standard-prefix><digits> (e.g. R1, C3, BT1); no numeric suffix / stray characters' % (ref,))
    pre = m.group(1).upper()
    if pre not in STANDARD_DESIGNATOR_PREFIXES:
        return ('DESIGNATOR_NONSTANDARD', 'designator %r uses non-standard prefix %r (allowed: %s)' % (ref, pre, '/'.join(STANDARD_DESIGNATOR_PREFIXES)))
    return None



def plan_hash(plan):
    """Canonical planHash: sha256 of the plan without `meta`, sorted keys, compact separators."""
    p = {k: v for k, v in plan.items() if k != 'meta'}
    s = json.dumps(p, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


_GROUNDISH = ('GND', 'AGND', 'DGND', 'PGND', 'GNDA', 'GNDD', 'GNDPWR', 'SGND', 'VSS', 'VEE', '0V')


def _is_groundish_name(name):
    u = str(name or '').upper().strip()
    if not u:
        return False
    return u in _GROUNDISH or u.endswith('GND') or u.startswith('GND')


def netname_issues(plan):
    """v3.27 (P4b): net-name hygiene warnings (non-blocking).

    Returns [{'code','net','message','fix'}].
      * NETNAME_SINGLETON : a net name is used by exactly ONE pin in the whole board -> likely typo / stray name.
      * NETNAME_SIMILAR   : the board uses several ground-like net names (GND + PGND + AGND ...) -> merge to GND
                            unless an explicit isolation (bead / 0R / net-tie) is intended.
    """
    out = []
    tn = plan.get('targetNetlist') or {}
    pins_by_net = {}
    for k, v in tn.items():
        net = str(v or '')
        if not net:
            continue
        pins_by_net.setdefault(net, []).append(str(k))
    for net, pins in pins_by_net.items():
        if len(pins) == 1:
            out.append({'code': 'NETNAME_SINGLETON', 'net': net, 'pins': pins,
                        'message': 'net %r is used by exactly ONE pin (%s) in this board -> likely a typo or a stray custom name' % (net, pins[0]),
                        'fix': 'use the standard net name (e.g. GND / VCC / SW / FB) or verify the pin really is a single-pin net (test point)'})
    gnd_like = sorted([n for n in pins_by_net if _is_groundish_name(n)])
    if len(gnd_like) >= 2:
        out.append({'code': 'NETNAME_SIMILAR', 'nets': gnd_like,
                    'message': 'several ground-like net names in this board: %s -> likely should be one GND net' % ', '.join(gnd_like),
                    'fix': 'merge them into GND unless an explicit isolation (bead / 0R / net-tie) is intended'})
    for net in pins_by_net:
        if len(str(net)) > 10:
            out.append({'code': 'NETNAME_LONG', 'net': net,
                        'message': 'net name %r is long (%d chars) -> wider label text box, more text-collision risk' % (net, len(str(net))),
                        'fix': 'shorten the net name (e.g. VIN_5V -> VIN5) to reduce label text width'})
    return out


def validate_plan(plan, check_hash=True, strict_frame=False):
    """Return (issues, stats). Never raises for malformed plans.

    strict_frame=True (v3.6, used by the REAL-EDA pre-write gate): additionally require that
    the frame / title-block geometry was MEASURED on the real page (REAL_PAGE_PNG_MEASUREMENT or
    REAL_READONLY_PROBE) with measurement fields that match the plan's pageBounds/keepouts.
    A TEST_FIXTURE frame (generic A4 template) is then a blocking error.
    """
    issues = []

    def add(code, path, message, fix=''):
        issues.append({'code': code, 'path': path, 'message': str(message)[:300], 'fix': str(fix)[:300]})

    if not isinstance(plan, dict):
        add('SCHEMA_ROOT_TYPE', '$', 'plan must be a JSON object', 'Top level must be an object with keys: ' + ', '.join(REQUIRED_TOP))
        return issues, {}

    for k in REQUIRED_TOP:
        if k not in plan:
            add('SCHEMA_MISSING_FIELD', k, 'missing required top-level field %r' % k, 'Add "%s" (see canonical/plan.schema.json)' % k)
    if plan.get('schema') != PLAN_SCHEMA:
        add('SCHEMA_VERSION', 'schema', 'schema must be %r, got %r' % (PLAN_SCHEMA, plan.get('schema')), 'Set "schema": "%s"' % PLAN_SCHEMA)
    for k in ('board', 'title', 'projectUuid', 'boardName', 'schematicName', 'pageName', 'pageUuid'):
        v = plan.get(k)
        if not isinstance(v, str) or not v.strip():
            add('SCHEMA_FIELD_EMPTY', k, '%s must be a non-empty string' % k,
                'Fill it from EDA: projectUuid=eda.dmt_Project.getCurrentProjectInfo().uuid; pageUuid/pageName/schematicName from eda.dmt_Schematic.getCurrentSchematicPageInfo()')

    if not isinstance(plan.get('board'),str) or any(c in plan['board'] for c in ('/',chr(92),':')) or plan['board'].strip(' .')=='':
        add('BOARD_ID_INVALID','board','Use a single board name, not a filesystem path')
    blocks = plan.get('blocks') if isinstance(plan.get('blocks'), list) else []
    parts = plan.get('parts') if isinstance(plan.get('parts'), list) else []
    pins = plan.get('pins') if isinstance(plan.get('pins'), dict) else {}
    bodies = plan.get('bodies') if isinstance(plan.get('bodies'), dict) else {}
    pinrot = plan.get('pinRot') if isinstance(plan.get('pinRot'), dict) else {}
    wires = plan.get('wires') if isinstance(plan.get('wires'), list) else []
    flags = plan.get('flags') if isinstance(plan.get('flags'), list) else []
    labels = plan.get('labels') if isinstance(plan.get('labels'), list) else []
    target = plan.get('targetNetlist') if isinstance(plan.get('targetNetlist'), dict) else {}
    nc = plan.get('nc') if isinstance(plan.get('nc'), list) else []
    batches = plan.get('batches') if isinstance(plan.get('batches'), dict) else {}
    meta = plan.get('meta') if isinstance(plan.get('meta'), dict) else {}

    # ---------------- blocks
    block_ids = []
    for bi, b in enumerate(blocks):
        if not isinstance(b, dict):
            add('BLOCK_TYPE', 'blocks[%d]' % bi, 'block must be an object', '{"id":"...", "refs":[...], "purpose":"..."}')
            continue
        bid = b.get('id')
        if not isinstance(bid, str) or not bid:
            add('BLOCK_ID', 'blocks[%d].id' % bi, 'block id must be a non-empty string')
        elif bid in block_ids:
            add('BLOCK_ID_DUPLICATE', 'blocks[%d].id' % bi, 'duplicate block id %r' % bid, 'Block ids must be unique')
        else:
            block_ids.append(bid)
        if not isinstance(b.get('refs'), list):
            add('BLOCK_REFS', 'blocks[%d].refs' % bi, 'refs must be a list of part refs')

    # ---------------- parts
    refs = []
    for pi, p in enumerate(parts):
        if not isinstance(p, dict):
            add('PART_TYPE', 'parts[%d]' % pi, 'part must be an object')
            continue
        for k in REQUIRED_PART:
            if k not in p:
                add('PART_MISSING_FIELD', 'parts[%d].%s' % (pi, k), 'part missing field %r' % k,
                    'Every part needs ref/lcsc/value/x/y/rot/block')
        ref = p.get('ref')
        if not isinstance(ref, str) or not REF_RE.match(ref or ''):
            add('PART_REF_INVALID', 'parts[%d].ref' % pi, 'invalid ref %r' % (ref,), 'Use e.g. R1, C2, U1, J1')
        elif ref in refs:
            add('PART_REF_DUPLICATE', 'parts[%d].ref' % pi, 'duplicate ref %r (already at parts[%d])' % (ref, refs.index(ref)),
                'Every part ref must be unique')
        else:
            refs.append(ref)
        # v3.25: DESIGNATOR_NONSTANDARD — BLOCKED (plan cannot be generated until fixed / renamed)
        if isinstance(ref, str) and ref:
            _dprob = designator_problem(ref)
            if _dprob:
                add(_dprob[0], 'parts[%d].ref' % pi, _dprob[1] + ' -> plan BLOCKED',
                    'Use standard designators only (R1, C3, U2, BT1, TP1, F1, L1 ...). One-click fix: `python plan_tool.py rename-designators --plan <plan.json> --out <plan2.json>` (auto-syncs parts/labels/nets/pins/wires)')

        if not isinstance(p.get('lcsc'), str) or not (p.get('lcsc') or '').strip():
            add('PART_LCSC_MISSING', 'parts[%d].lcsc' % pi, 'lcsc must be a non-empty LCSC part number', 'e.g. "C25804" — do not guess: if unknown, add a blocked entry and leave selection unverified')
        if not _is_num(p.get('x')) or not _is_num(p.get('y')):
            add('PART_COORD_INVALID', 'parts[%d].x/y' % pi, 'x,y must be numbers (schematic grid, 10mil units)', 'Use integer grid coordinates like 300, 420')
        if p.get('rot') not in ROTS:
            add('PART_ROT_INVALID', 'parts[%d].rot' % pi, 'rot must be one of 0/90/180/270, got %r' % (p.get('rot'),), 'Set rot to 0, 90, 180 or 270')
        if p.get('block') not in block_ids:
            add('PART_BLOCK_UNKNOWN', 'parts[%d].block' % pi, 'part block %r is not a block id' % (p.get('block'),), 'Use one of: %s' % ', '.join(block_ids))

    # blocks refs vs parts
    brefs = []
    for bi, b in enumerate(blocks):
        for ri, r in enumerate(b.get('refs') or []):
            if r not in refs:
                add('BLOCK_REF_UNKNOWN', 'blocks[%d].refs[%d]' % (bi, ri), 'block references unknown part %r' % (r,))
            if r in brefs:
                add('BLOCK_REF_DUPLICATE', 'blocks[%d].refs[%d]' % (bi, ri), 'part %r is listed in two blocks' % (r,))
            brefs.append(r)
    for r in refs:
        if r not in brefs:
            add('BLOCK_REF_MISSING', 'blocks[*].refs', 'part %r is not listed in any block' % r, 'Add it to a block refs list')

    # ---------------- pins / bodies / pinRot
    for r in refs:
        if r not in pins:
            add('PINS_MISSING', 'pins.%s' % r, 'pins[%r] missing: every part needs its pin coordinates' % r,
                'Add pins.%s = {"1":[x,y], ...} matching the symbol pins' % r)
            continue
        pm = pins.get(r)
        if not isinstance(pm, dict) or not pm:
            add('PINS_TYPE', 'pins.%s' % r, 'pins.%s must be a non-empty object {"pin": [x,y]}' % r)
            continue
        for pn, xy in pm.items():
            if not (isinstance(xy, list) and len(xy) == 2 and _is_num(xy[0]) and _is_num(xy[1])):
                add('PIN_COORD_INVALID', 'pins.%s.%s' % (r, pn), 'pin coordinate must be [x, y] numbers', 'Fix pins.%s.%s' % (r, pn))
        if r not in bodies:
            add('BODY_MISSING', 'bodies.%s' % r, 'bodies[%r] missing: needed for overlap/geometry checks' % r, 'Add bodies.%s = [x0,y0,x1,y1]' % r)
        else:
            bd = bodies.get(r)
            if not (isinstance(bd, list) and len(bd) == 4 and all(_is_num(x) for x in bd) and bd[0] < bd[2] and bd[1] < bd[3]):
                add('BODY_INVALID', 'bodies.%s' % r, 'body must be [x0,y0,x1,y1] with x0<x1, y0<y1')
    for r in list(pins):
        if r not in refs:
            add('PINS_EXTRA_REF', 'pins.%s' % r, 'pins has %r but there is no such part' % r, 'Remove pins.%s or add the part' % r)
    for r in list(bodies):
        if r not in refs:
            add('BODIES_EXTRA_REF', 'bodies.%s' % r, 'bodies has %r but there is no such part' % r)
    for k, v in pinrot.items():
        if not PIN_RE.match(str(k)) or k not in target and k.split('.', 1)[0] not in pins:
            add('PINROT_UNKNOWN_PIN', 'pinRot.%s' % k, 'pinRot key %r is not a pin (REF.PIN)' % k)
        elif v not in ROTS:
            add('PINROT_INVALID', 'pinRot.%s' % k, 'pinRot value must be 0/90/180/270, got %r' % (v,))

    # ---------------- targetNetlist / nc
    all_pins = set('%s.%s' % (r, pn) for r in refs for pn in (pins.get(r) or {}))
    for k in target:
        if k not in all_pins:
            add('TARGET_NETLIST_PIN_UNKNOWN', 'targetNetlist.%s' % k, 'targetNetlist references unknown pin %r' % k,
                'Key must be "REF.PIN" of a pin listed in pins')
        elif not isinstance(target[k], str):
            add('TARGET_NETLIST_VALUE', 'targetNetlist.%s' % k, 'net name must be a string ("" = no-connect)')
    for k in sorted(all_pins):
        if k not in target:
            add('TARGET_NETLIST_PIN_MISSING', 'targetNetlist', 'pin %r has no entry in targetNetlist' % k,
                'Add "targetNetlist": {"%s": "<NET or empty string>"}' % k)
    if len(nc) != len(set(map(str, nc))):
        add('NC_DUPLICATE', 'nc', 'nc list contains duplicates')
    for i, k in enumerate(nc):
        if k not in all_pins:
            add('NC_PIN_UNKNOWN', 'nc[%d]' % i, 'nc lists unknown pin %r' % (k,))
    want_nc = sorted(k for k, v in target.items() if v == '')
    if sorted(map(str, nc)) != want_nc:
        miss = [k for k in want_nc if k not in set(map(str, nc))]
        extra = [k for k in map(str, nc) if k not in set(want_nc)]
        add('NC_MISMATCH', 'nc', 'nc != pins with empty target net: missing=%s extra=%s' % (miss[:8], extra[:8]),
            'Set nc to exactly the pins whose targetNetlist value is "" (missing: %s; extra: %s)' % (miss[:5], extra[:5]))

    # ---------------- route batches coverage
    rblocks = batches.get('route') if isinstance(batches.get('route'), list) else []
    pblocks = batches.get('place') if isinstance(batches.get('place'), list) else []
    if not rblocks:
        add('BATCHES_ROUTE_MISSING', 'batches.route', 'batches.route must be a non-empty list', 'Group wires/flags/labels into route blocks')
    if not pblocks:
        add('BATCHES_PLACE_MISSING', 'batches.place', 'batches.place must be a non-empty list', 'Group parts into place batches')
    seen_names = set()
    cov = {'wires': {}, 'flags': {}, 'labels': {}}
    for bi, b in enumerate(rblocks):
        if not isinstance(b, dict):
            add('BATCH_TYPE', 'batches.route[%d]' % bi, 'route batch must be an object')
            continue
        nm = b.get('name')
        if not isinstance(nm, str) or not nm:
            add('BATCH_NAME', 'batches.route[%d].name' % bi, 'route block name must be a non-empty string')
        elif nm in seen_names:
            add('BATCH_NAME_DUPLICATE', 'batches.route[%d].name' % bi, 'duplicate route block name %r' % nm)
        else:
            seen_names.add(nm)
        for kind, arr in (('wires', wires), ('flags', flags), ('labels', labels)):
            ids = b.get(kind, [])
            if not isinstance(ids, list):
                add('BATCH_LIST_TYPE', 'batches.route[%d].%s' % (bi, kind), '%s must be a list of indices' % kind)
                continue
            for j, idx in enumerate(ids):
                if not isinstance(idx, int) or isinstance(idx, bool) or idx < 0 or idx >= len(arr):
                    add('BATCH_INDEX_OUT_OF_RANGE', 'batches.route[%d].%s[%d]' % (bi, kind, j),
                        'index %r out of range for %s (len=%d)' % (idx, kind, len(arr)),
                        'Use an integer index in 0..%d' % (len(arr) - 1))
                    continue
                if idx in cov[kind]:
                    add('BATCH_ITEM_DUPLICATE', 'batches.route[%d].%s[%d]' % (bi, kind, j),
                        '%s[%d] appears in more than one route batch (first: %s)' % (kind, idx, cov[kind][idx]),
                        'Each item must belong to exactly one route block')
                else:
                    cov[kind][idx] = nm
    for kind, arr in (('wires', wires), ('flags', flags), ('labels', labels)):
        miss = [i for i in range(len(arr)) if i not in cov[kind]]
        if miss:
            add('BATCH_COVERAGE_MISSING', 'batches.route', '%s indices not in any route batch: %s' % (kind, miss[:12]),
                'Add them to a route block (each wire/flag/label exactly once)')
    # wire/flag/label item fields
    for wi, w in enumerate(wires):
        if not isinstance(w, dict) or not isinstance(w.get('pts'), list):
            add('WIRE_TYPE', 'wires[%d]' % wi, 'wire must be an object with pts:[x,y,...]'); continue
        pts = w['pts']
        if len(pts) < 4 or len(pts) % 2 != 0 or not all(_is_num(v) for v in pts):
            add('WIRE_PTS_INVALID', 'wires[%d].pts' % wi, 'pts must be an even-length numeric list, at least 4 numbers', 'e.g. [x1,y1,x2,y2] or a polyline [x1,y1,x2,y2,x3,y3]')
        if w.get('net') is not None and not isinstance(w.get('net'), str):
            add('WIRE_NET_TYPE', 'wires[%d].net' % wi, 'net must be a string or null')
        if 'batch' in w and w['batch'] != cov['wires'].get(wi):
            add('WIRE_BATCH_FIELD', 'wires[%d].batch' % wi, 'wires[%d].batch=%r != route batch %r that lists it' % (wi, w.get('batch'), cov['wires'].get(wi)),
                'Keep wires[i].batch equal to the route block name that contains i')
        for k in range(0, len(pts) - 3, 2):
            if pts[k] != pts[k+2] and pts[k+1] != pts[k+3]:
                add('WIRE_DIAGONAL', 'wires[%d].pts' % wi, 'Use horizontal and vertical segments only')
            if abs(pts[k] - pts[k + 2]) + abs(pts[k + 1] - pts[k + 3]) < 1e-9:
                add('WIRE_ZERO_LENGTH', 'wires[%d].pts' % wi, 'zero-length segment at (%s,%s)' % (pts[k], pts[k + 1]), 'Remove the duplicate point')
    for fi, f in enumerate(flags):
        if not isinstance(f, dict) or not _is_num(f.get('x')) or not _is_num(f.get('y')):
            add('FLAG_TYPE', 'flags[%d]' % fi, 'flag must be an object with numeric x,y', '{"x":450,"y":280,"batch":"..."}')
        if 'batch' in (f or {}) and f['batch'] != cov['flags'].get(fi):
            add('FLAG_BATCH_FIELD', 'flags[%d].batch' % fi, 'flags[%d].batch != route batch that lists it' % fi)
    for li, lab in enumerate(labels):
        if not isinstance(lab, dict):
            add('LABEL_TYPE', 'labels[%d]' % li, 'label must be an object'); continue
        k = '%s.%s' % (lab.get('ref'), lab.get('pin'))
        if k not in all_pins:
            add('LABEL_PIN_MISSING', 'labels[%d]' % li, 'label references unknown pin %r (ref=%r pin=%r)' % (k, lab.get('ref'), lab.get('pin')),
                'labels[i].ref / .pin must name an existing part pin')
        if not isinstance(lab.get('net'), str) or not lab.get('net'):
            add('LABEL_NET', 'labels[%d].net' % li, 'label net must be a non-empty string')
        elif k in target and target[k] != lab['net']:
            add('LABEL_NET_MISMATCH', 'labels[%d].net' % li, 'label net %r != targetNetlist[%s]=%r' % (lab['net'], k, target[k]),
                'Label net must equal the target net of its pin')
        if 'batch' in lab and lab['batch'] != cov['labels'].get(li):
            add('LABEL_BATCH_FIELD', 'labels[%d].batch' % li, 'labels[%d].batch != route batch that lists it' % li)
    # place batches
    pcov = {}
    for bi, b in enumerate(pblocks):
        if not isinstance(b, dict):
            add('PLACE_BATCH_TYPE', 'batches.place[%d]' % bi, 'place batch must be an object'); continue
        if not isinstance(b.get('name'), str) or not b.get('name'):
            add('PLACE_BATCH_NAME', 'batches.place[%d].name' % bi, 'place batch name must be a non-empty string')
        for ri, r in enumerate(b.get('refs') or []):
            if r not in refs:
                add('PLACE_BATCH_REF_UNKNOWN', 'batches.place[%d].refs[%d]' % (bi, ri), 'unknown part ref %r' % (r,))
            elif r in pcov:
                add('PLACE_BATCH_REF_DUPLICATE', 'batches.place[%d].refs[%d]' % (bi, ri), 'part %r placed twice (first: %s)' % (r, pcov[r]))
            else:
                pcov[r] = b.get('name')
    missp = [r for r in refs if r not in pcov]
    if missp:
        add('PLACE_BATCH_COVERAGE_MISSING', 'batches.place', 'parts not in any place batch: %s' % missp[:12], 'Add every part ref to exactly one place batch')

    # ---------------- optional layoutIntent (rc2: 外围归属 + 布局意图 for the PCB sandbox)
    li = plan.get('layoutIntent')
    if li is not None:
        if not isinstance(li, dict):
            add('LAYOUT_INTENT_TYPE', 'layoutIntent', 'layoutIntent must be an object {groups?, parts?, constraints?}')
        else:
            lg = li.get('groups')
            if lg is not None:
                if not isinstance(lg, dict):
                    add('LAYOUT_INTENT_GROUPS_TYPE', 'layoutIntent.groups', 'layoutIntent.groups must be an object keyed by block id')
                else:
                    for g, gv in lg.items():
                        gp = 'layoutIntent.groups.%s' % g
                        if g not in block_ids:
                            add('LAYOUT_INTENT_GROUP_UNKNOWN', gp, 'layoutIntent.groups[%r] is not a block id (blocks: %s)' % (g, ', '.join(block_ids[:8])))
                        elif not isinstance(gv, dict):
                            add('LAYOUT_INTENT_GROUP_TYPE', gp, 'group layout intent must be an object')
                        else:
                            if gv.get('priority') not in (None, 'high', 'medium', 'low'):
                                add('LAYOUT_INTENT_PRIORITY', gp + '.priority', 'priority must be high|medium|low, got %r' % (gv.get('priority'),))
                            for k in ('role', 'placement', 'notes'):
                                if k in gv and not isinstance(gv[k], str):
                                    add('LAYOUT_INTENT_GROUP_FIELD', gp + '.' + k, '%s must be a string' % k)
            lp = li.get('parts')
            if lp is not None:
                if not isinstance(lp, dict):
                    add('LAYOUT_INTENT_PARTS_TYPE', 'layoutIntent.parts', 'layoutIntent.parts must be an object keyed by ref')
                else:
                    for r, pv in lp.items():
                        pp2 = 'layoutIntent.parts.%s' % r
                        if r not in refs:
                            add('LAYOUT_INTENT_PART_UNKNOWN', pp2, 'layoutIntent.parts[%r] is not a part ref' % (r,))
                        elif not isinstance(pv, dict):
                            add('LAYOUT_INTENT_PART_TYPE', pp2, 'part layout intent must be an object')
                        else:
                            if pv.get('priority') not in (None, 'high', 'medium', 'low'):
                                add('LAYOUT_INTENT_PRIORITY', pp2 + '.priority', 'priority must be high|medium|low, got %r' % (pv.get('priority'),))
                            near = pv.get('near')
                            if near is not None:
                                if not isinstance(near, list):
                                    add('LAYOUT_INTENT_NEAR_TYPE', pp2 + '.near', 'near must be a list of refs / "REF.PIN"')
                                else:
                                    for ni, nv in enumerate(near):
                                        if not isinstance(nv, str) or (nv not in refs and nv not in all_pins and nv.split('.', 1)[0] not in refs):
                                            add('LAYOUT_INTENT_NEAR_UNKNOWN', '%s.near[%d]' % (pp2, ni), 'near target %r is not a part ref or REF.PIN' % (nv,))
            cons = li.get('constraints')
            if cons is not None and not isinstance(cons, list):
                add('LAYOUT_INTENT_CONSTRAINTS_TYPE', 'layoutIntent.constraints', 'constraints must be a list of strings')

    # ---------------- frame / title-block keepout hard gate (v3.2: pageBounds + keepouts + frameVerified REQUIRED)
    #   * contract issues: PAGE_BOUNDS_MISSING / FRAME_NOT_VERIFIED / FRAME_EVIDENCE_* / KEEPOUTS_*
    #   * real-geometry issues: BODY_/PIN_/WIRE_/LABEL_/FLAG_ + _OUT_OF_BOUNDS / _KEEPOUT
    #   * never optional, never whitelisted: a plan without a verified frame cannot pass validate
    from . import frame as _frame
    _pb, _ko, _contract_issues = _frame.get_contract(plan)
    for it in _contract_issues:
        add(it['code'], it['path'], it['message'], it.get('fix', ''))
    for it in _frame.frame_issues(plan, _pb, _ko):
        add(it['code'], it['path'], it['message'], it.get('fix', ''))

    # ---------------- text-box model (v3.3): net-label text boxes predicted BEFORE EDA from real-readback calibration
    from . import textmodel as _textmodel
    _text_issues = _textmodel.text_issues(plan)
    for it in _text_issues:
        add(it['code'], it['path'], it['message'], it.get('fix', ''))
    _tm = _textmodel.text_metrics_report(plan)

    # ---------------- v3.6 STRICT frame gate (real EDA pre-write): evidence must be MEASURED on this page
    if strict_frame:
        _ev = plan.get('frameEvidence') if isinstance(plan.get('frameEvidence'), dict) else {}
        _lvl = str(_ev.get('evidenceLevel') or '')
        if _lvl == 'TEST_FIXTURE' or str(_ev.get('fixtureId') or '').upper().startswith('TEST'):
            add('FRAME_EVIDENCE_TEST_FIXTURE', 'frameEvidence.evidenceLevel',
                'frameEvidence is a TEST_FIXTURE (generic template) — real EDA needs measured evidence of THIS page',
                'run `python frame_tool.py inspect --session <id> --out frame-evidence.json` (v3.6 auto-measures the title block from the page PNG) then `plan_tool.py frame apply-evidence --plan p --evidence frame-evidence.json`')
        elif _lvl not in ('REAL_PAGE_PNG_MEASUREMENT', 'REAL_READONLY_PROBE') or _ev.get('verifiedOnRealPage') is not True:
            add('FRAME_EVIDENCE_NOT_MEASURED', 'frameEvidence.evidenceLevel',
                'frameEvidence.evidenceLevel=%r / verifiedOnRealPage=%r: real EDA requires a measurement of this page' % (_lvl, _ev.get('verifiedOnRealPage')),
                'use frame_tool.py inspect (v3.6 auto PNG measurement) + plan_tool.py frame apply-evidence')
        _m = _ev.get('measurement') if isinstance(_ev.get('measurement'), dict) else None
        if not _m or not _m.get('titleBlockRectLogical') or not _m.get('pageBoundsLogical'):
            add('FRAME_EVIDENCE_MEASUREMENT_MISSING', 'frameEvidence.measurement',
                'frameEvidence.measurement{titleBlockRectLogical,pageBoundsLogical,method} is missing — cannot verify the keepout is a real measurement',
                'frame_tool.py inspect writes it automatically (v3.6)')
        else:
            def _same_rect(a, b, tol=1.0):
                return isinstance(a, list) and isinstance(b, list) and len(a) == 4 and len(b) == 4 and all(abs(float(x) - float(y)) <= tol for x, y in zip(a, b))
            if not _same_rect(plan.get('pageBounds'), _m.get('pageBoundsLogical')):
                add('FRAME_EVIDENCE_MEASUREMENT_MISMATCH', 'pageBounds',
                    'plan.pageBounds %r does not match frameEvidence.measurement.pageBoundsLogical %r (±1)' % (plan.get('pageBounds'), _m.get('pageBoundsLogical')),
                    're-apply the measured evidence with plan_tool.py frame apply-evidence (do not edit pageBounds by hand)')
            _kos = plan.get('keepouts') if isinstance(plan.get('keepouts'), list) else []
            if not any(isinstance(k, dict) and k.get('id') == 'TITLE_BLOCK' and _same_rect(k.get('rect'), _m.get('titleBlockRectLogical')) for k in _kos):
                add('FRAME_EVIDENCE_MEASUREMENT_MISMATCH', 'keepouts',
                    'no TITLE_BLOCK keepout equals frameEvidence.measurement.titleBlockRectLogical %r (±1)' % (_m.get('titleBlockRectLogical'),),
                    'use the measured TITLE_BLOCK rect from frameEvidence (plan_tool.py frame apply-evidence) — never shrink/move it to pass')

    # ---------------- v3.17: measurement<->keepout consistency ALSO in the default (non-strict) validate.
    # (rc16 corrected plan kept the OLD y-down keepout while frameEvidence.measurement was y-up ->
    #  preview drew the keepout at TOP; strict validate would have caught it, default validate did not.)
    if not strict_frame:
        _ev2 = plan.get('frameEvidence') if isinstance(plan.get('frameEvidence'), dict) else {}
        _m2 = _ev2.get('measurement') if isinstance(_ev2.get('measurement'), dict) else None
        if _m2 and (_m2.get('titleBlockRectLogical') or _m2.get('pageBoundsLogical')):
            def _same_rect2(a, b, tol=1.0):
                return isinstance(a, list) and isinstance(b, list) and len(a) == 4 and len(b) == 4 and all(abs(float(x) - float(y)) <= tol for x, y in zip(a, b))
            if _m2.get('pageBoundsLogical') and not _same_rect2(plan.get('pageBounds'), _m2.get('pageBoundsLogical')):
                add('FRAME_EVIDENCE_MEASUREMENT_MISMATCH', 'pageBounds',
                    'plan.pageBounds %r does not match frameEvidence.measurement.pageBoundsLogical %r (±1)' % (plan.get('pageBounds'), _m2.get('pageBoundsLogical')),
                    're-apply the measured evidence with plan_tool.py frame apply-evidence (do not edit pageBounds by hand)')
            _kos2 = plan.get('keepouts') if isinstance(plan.get('keepouts'), list) else []
            if _m2.get('titleBlockRectLogical') and not any(isinstance(k, dict) and k.get('id') == 'TITLE_BLOCK' and _same_rect2(k.get('rect'), _m2.get('titleBlockRectLogical')) for k in _kos2):
                add('FRAME_EVIDENCE_MEASUREMENT_MISMATCH', 'keepouts',
                    'no TITLE_BLOCK keepout equals frameEvidence.measurement.titleBlockRectLogical %r (±1)' % (_m2.get('titleBlockRectLogical'),),
                    'use the measured TITLE_BLOCK rect from frameEvidence (plan_tool.py frame apply-evidence) — never shrink/move it to pass')

    # ---------------- v3.16 electrical semantic audit (pinName based; only when pinNames attached)
    _elec_unverified = []
    if isinstance(plan.get('pinNames'), dict) and plan.get('pinNames'):
        from . import elecaudit as _ea
        _er = _ea.audit(plan)
        for e in _er.get('errors', []):
            add(e.get('code', 'ELEC_ERROR'), (e.get('ref') or '') + '.' + str(e.get('pin') or e.get('pins') or ''), e.get('message', ''), 'fix the net/pin per device pinName; never delete the check')
        for w in _er.get('warnings', []):
            # v3.27.3-rc27-geometry-hardgate: an UNVERIFIED polarity is NOT a plan error.  It stays visible in
            # stats.elecUnverified and the final gate reports PASS_WITH_BLOCKED (product
            # COMPLETE_WITH_BLOCKED) instead of guessing PASS/COMPLETE.
            if str(w.get('code', '')).endswith('UNVERIFIED'):
                _elec_unverified.append({'code': w.get('code'), 'ref': w.get('ref'),
                                         'message': str(w.get('message', ''))[:200]})
                continue
            add('ELEC_WARN_' + w.get('code', 'WARN'), w.get('ref', ''), w.get('message', ''), 'confirm the device role/polarity manually')

    # ---------------- meta / planHash
    for k in REQUIRED_META:
        if k not in meta:
            add('META_MISSING_FIELD', 'meta.%s' % k, 'meta.%s is required' % k, 'meta.planHash = plancheck.plan_hash(plan) (sha256 of plan without meta)')
    if meta.get('schema') not in (None, PLAN_SCHEMA):
        add('META_SCHEMA', 'meta.schema', 'meta.schema must be %r' % PLAN_SCHEMA)
    if check_hash and meta.get('planHash'):
        h = plan_hash(plan)
        if h != meta.get('planHash'):
            add('PLAN_HASH_MISMATCH', 'meta.planHash', 'planHash mismatch: meta=%s recomputed=%s' % (str(meta.get('planHash'))[:16], h[:16]),
                'Recompute: python plan_tool.py hash --plan <file> (or delete meta.planHash and re-init). Do not hand-edit the hash.')
    if plan.get('blocked') is not None:
        if not isinstance(plan['blocked'], list):
            add('BLOCKED_TYPE', 'blocked', 'blocked must be a list')
        else:
            for bi, b in enumerate(plan['blocked']):
                if isinstance(b, dict):
                    if not b.get('id') or not b.get('reason'):
                        add('BLOCKED_FIELD', 'blocked[%d]' % bi, 'blocked entry needs id and reason', '{"id":"VIN_RANGE","reason":"..."}')
                elif not isinstance(b, str) or not b:
                    add('BLOCKED_FIELD', 'blocked[%d]' % bi, 'blocked entry must be a string or {id,reason}')

    # ---------------- geometry + connectivity simulation (only when structure is sane)
    structural = any(i['code'].startswith(('SCHEMA', 'PART_', 'PINS_', 'BODY', 'TARGET_', 'NC_', 'BATCH', 'WIRE_', 'LABEL_', 'FLAG_', 'BLOCK', 'PLACE_', 'META')) for i in issues)
    if not structural and parts and pins and wires is not None and bodies:
        try:
            probs = offline.geometry_problems(plan)
        except Exception as e:  # pragma: no cover - defensive
            probs = ['GEOMETRY-CHECK-CRASH %s' % str(e)[:100]]
        for pr in probs:
            add('GEOMETRY', _geometry_path(pr), pr,
                'Fix the plan geometry (move a wire/part/flag); run plan_tool.py validate again')
        try:
            got, diffs, conflicts = offline.simulate(plan)
        except Exception as e:  # pragma: no cover
            got, diffs, conflicts = {}, [('<crash>', '', str(e)[:80])], []
        for k, tv, gv in diffs:
            add('CONNECTIVITY_SIM_DIFF', 'targetNetlist.%s' % k, 'offline connectivity simulation: pin %s target=%r simulated=%r' % (k, tv, gv),
                'The drawn wires/flags/labels do not produce the target net. Check wires near %s or the target net.' % k)
        for k, ns in conflicts:
            add('CONNECTIVITY_SIM_CONFLICT', 'wires', 'pin %s is connected to multiple named nets by the drawing: %s' % (k, ns),
                'Remove the short/overlap between those nets')
        # ---------------- rc27.3 (Codex P0): unified geometry clearance engine — HARD issues.
        # Includes positive edge gaps (BODY_CLEARANCE / WIRE_BODY_CLEARANCE), pin clearance,
        # keepout/page margins, wire-vs-wire (net-aware; legal X crossing -> notice, not here),
        # text-vs-wire and flag collisions.  Same-net T branch / pin junction is a legal connection.
        try:
            from . import geometry_engine as _ge
            _gq = _ge.audit(plan)
            for it in _gq.get('issues', []):
                add('GEOM_' + it['code'], 'geometry', it.get('message', '')[:280],
                    (it.get('suggestion') or '')[:200] + '  [objects=%s xy=%s nets=%s]' % (
                        it.get('objects'), it.get('xy'), it.get('nets')))
            _geom_stat = {'issueCount': _gq.get('issueCount', 0), 'notices': _gq.get('noticeCount', 0)}
        except Exception as e:  # pragma: no cover - defensive
            add('GEOMETRY_ENGINE_FAILED','geometry',str(e)[:160])
            _geom_stat = {'crash': str(e)[:160]}

    if 'draft' in plan and plan.get('wireMode')!='tree-v1':
        add('DRAFT_MODE','wireMode','Rebuild clean plan')
    if plan.get('wireMode')=='tree-v1' and not issues:
        try:
            from .neat import lettering,branches
            if any(not w.get('net') for w in wires) or [w['pts'] for w in branches(wires)]!=[w['pts'] for w in wires]:
                add('TREE_SPLIT_INVALID','wires','Rebuild clean branches from the recipe')
            if plan.get('draft')!=lettering(plan):
                add('DRAFT_STALE','draft','Geometry or text positions changed. Rebuild from the source recipe.')
        except Exception as e:
            add('DRAFT_INVALID','draft',str(e)[:180])
    stats = {'parts': len(parts), 'wires': len(wires), 'flags': len(flags), 'labels': len(labels),
             'nc': len(nc), 'routeBlocks': len(rblocks), 'placeBatches': len(pblocks), 'issues': len(issues),
             'frameIssues': sum(1 for i in issues if i['code'] in _frame.FRAME_CODES),
             'pageBounds': plan.get('pageBounds') if isinstance(plan.get('pageBounds'), list) else None,
             'keepouts': len(plan.get('keepouts')) if isinstance(plan.get('keepouts'), list) else 0,
             'textIssues': len(_text_issues), 'textMetrics': _tm}
    try:
        stats['wireCollisionWarnings'] = len(_textmodel.wire_issues(plan))
    except Exception:
        stats['wireCollisionWarnings'] = 0
    try:
        _nn = netname_issues(plan)
        stats['netnameWarnings'] = len(_nn)
        stats['netnameWarningDetail'] = [{'code': x['code'], 'net': x.get('net'), 'message': x['message'][:160]} for x in _nn[:10]]
    except Exception:
        stats['netnameWarnings'] = 0
    stats['elecUnverified'] = _elec_unverified
    stats['geometryEngine'] = locals().get('_geom_stat', {})
    return issues, stats


def _geometry_path(pr):
    """Best-effort field path for an offline.geometry_problems() string."""
    m = re.search(r'wire(\d+)', pr)
    if m:
        return 'wires[%s].pts' % m.group(1)
    m = re.search(r'label(\d+)', pr)
    if m:
        return 'labels[%s]' % m.group(1)
    m = re.search(r'flag\(([-\d.]+),([-\d.]+)\)|FLAG-BODY \(([-\d.]+),([-\d.]+)\)', pr)
    if m:
        return 'flags'
    m = re.search(r'\b([A-Z][A-Z0-9_]*\d+)\b', pr)
    if m:
        return 'bodies.%s' % m.group(1)
    return 'geometry'


def summary_text(issues, limit=20):
    out = []
    for it in issues[:limit]:
        out.append('%-30s %-28s %s' % (it['code'], it['path'], it['message'][:120]))
    if len(issues) > limit:
        out.append('... (%d more)' % (len(issues) - limit))
    return '\n'.join(out)
