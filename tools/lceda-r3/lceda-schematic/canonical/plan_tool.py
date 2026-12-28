#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""plan_tool.py — create / validate / hash a schematic plan (v3.1.0-rc2).

  python plan_tool.py init --board <name> --out <plan.json> [--example]
  python plan_tool.py validate --plan <plan.json> [--json]
  python plan_tool.py hash --plan <plan.json> [--write]

Exit codes: validate 0 = valid, 1 = issues; init/hash 0 = ok, 1 = error.
`validate` prints every issue as: CODE  field.path  message  | fix: ...
"""
import argparse
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lib import plancheck  # noqa: E402


def _load(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def _write(p, plan):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)
        f.write('\n')


def cmd_init(a):
    out = os.path.abspath(a.out)
    if os.path.exists(out) and not a.force:
        print('refusing to overwrite existing file: %s (use --force)' % out, file=sys.stderr)
        return 1
    if a.example:
        ex = _load(os.path.join(HERE, 'plan.example.json'))
        ex['board'] = a.board
        ex['boardName'] = a.board
        ex['title'] = 'minimal example for board ' + a.board
        ex['meta']['board'] = a.board
        ex['meta']['source'] = os.path.basename(out)
        ex['meta']['planHash'] = plancheck.plan_hash(ex)
        _write(out, ex)
        print('wrote example plan: %s' % out)
        print('NOTE: projectUuid/pageUuid are PLACEHOLDERS (00000000-...). Replace them with the real UUIDs of your authorised blank page and run `plan_tool.py hash --plan <file> --write`.')
        return 0
    tpl = {
        'schema': 'schematic-plan/1',
        'board': a.board,
        'title': 'TODO: short title of this circuit',
        'projectUuid': '',
        'boardName': a.board,
        'schematicName': '',
        'pageName': '',
        'pageUuid': '',
        'blocks': [],
        'parts': [],
        'wires': [],
        'flags': [],
        'labels': [],
        'targetNetlist': {},
        'nc': [],
        'pins': {},
        'bodies': {},
        'pinRot': {},
        'batches': {'place': [], 'route': []},
        'blocked': [],
        'pageBounds': [],
        'keepouts': [],
        'frameVerified': False,
        'frameEvidence': {},
        'meta': {'schema': 'schematic-plan/1', 'board': a.board, 'planHash': '', 'generatedAt': '', 'checker': 'plan_tool/3.2.0-rc3', 'source': os.path.basename(out)},
        '_todo': [
            'Fill projectUuid / schematicName / pageName / pageUuid from the authorised blank page (eda.dmt_Project.getCurrentProjectInfo(), eda.dmt_Schematic.getCurrentSchematicPageInfo()).',
            'FRAME (MANDATORY, v3.2): pageBounds=[x0,y0,x1,y1] (safe content area), keepouts=[{id:TITLE_BLOCK,rect,reason}], frameVerified=true, frameEvidence={projectUuid,pageUuid,source,evidenceLevel}. Run `python frame_tool.py inspect --session <id> --out frame-evidence.json` (read-only). If it returns FRAME_GEOMETRY_UNVERIFIED / BLOCKED do NOT guess from an A4 template. Tests/examples use the documented TEST fixture: `python plan_tool.py frame apply-fixture --plan <file> --fixture fixtures/frame/frame-A4-test.json`.',
            'Then: `python plan_tool.py fit-layout --plan <file> --out fitted.json` (minimal rigid translation; BLOCKED if it cannot fit) and `python plan_tool.py render --plan fitted.json --out fitted-preview.png --svg fitted-preview.svg` (pre-drawing preview — inspect it BEFORE asking for real EDA authorisation).',
            'Add parts (ref, lcsc, value, x, y, rot, block), blocks (id, refs, purpose), pins (ref -> {pin: [x,y]}), bodies (ref -> [x0,y0,x1,y1]), pinRot (REF.PIN -> 0|90|180|270).',
            'Declare targetNetlist for EVERY pin ("" = no-connect), list those pins in nc, then add wires/flags/labels and put every index into batches.route[].{wires,flags,labels}; every part into batches.place[].refs.',
            'If selection / datasheet data is missing, add {"id":"...","reason":"..."} to blocked — never guess.',
            'Run: python plan_tool.py validate --plan <file>   (fix every issue, then re-run until 0 issues)',
            'Run: python plan_tool.py hash --plan <file> --write   (or validate will tell you meta.planHash is stale)',
            'Only then ask the user to confirm the blank page + clearing permission; execute: python run_eda.py --plan <file> --session <id> --out <out> --fresh --allow-clear',
        ],
    }
    _write(out, tpl)
    print('wrote plan template: %s' % out)
    print('Next: fill it (see _todo), then: python plan_tool.py validate --plan "%s"' % out)
    return 0


def cmd_validate(a):
    try:
        plan = _load(a.plan)
    except Exception as e:
        print(json.dumps({'ok': False, 'error': {'code': 'PLAN_UNREADABLE', 'message': str(e)[:200]}}, ensure_ascii=False))
        return 1
    issues, stats = plancheck.validate_plan(plan, strict_frame=getattr(a, 'strict_frame', False))
    try:
        from lib import textmodel as _tm
        _wc = _tm.wire_issues(plan) if isinstance(plan, dict) else []
    except Exception:
        _wc = []
    try:
        _nnw = plancheck.netname_issues(plan) if isinstance(plan, dict) else []
    except Exception:
        _nnw = []
    if isinstance(stats, dict):
        stats['wireCollisionWarnings'] = len(_wc)
        stats['netnameWarnings'] = len(_nnw)
    if a.json:
        print(json.dumps({'ok': not issues, 'plan': a.plan, 'planHash': plancheck.plan_hash(plan) if isinstance(plan, dict) else None,
                          'stats': stats, 'issueCount': len(issues), 'issues': issues}, ensure_ascii=False, indent=1))
    else:
        print('plan: %s' % a.plan)
        if isinstance(plan, dict):
            print('board=%r title=%r stats=%s' % (plan.get('board'), plan.get('title'), json.dumps(stats, ensure_ascii=False)))
        if _wc:
            print('WIRE COLLISION WARNINGS (%d, non-blocking): %s' % (len(_wc), '; '.join(x['message'][:120] for x in _wc[:4])))
        if _nnw:
            print('NETNAME WARNINGS (%d, non-blocking): %s' % (len(_nnw), '; '.join(('[' + x['code'] + '] ' + x['message'][:110]) for x in _nnw[:5])))
        _eu = (stats or {}).get('elecUnverified') or [] if isinstance(stats, dict) else []
        if _eu:
            print('ELECTRICAL UNVERIFIED (%d, non-blocking -> final gate PASS_WITH_BLOCKED): %s' % (
                len(_eu), '; '.join(('%s %s' % (x.get('code'), x.get('ref') or '')) for x in _eu[:5])))
        if not issues:
            print('VALID: 0 issues. planHash=%s' % plancheck.plan_hash(plan))
            if plan.get('blocked'):
                print('BLOCKED declared (%d): %s' % (len(plan['blocked']), ', '.join((b.get('id') if isinstance(b, dict) else str(b)) for b in plan['blocked'])))
        else:
            print('INVALID: %d issue(s):' % len(issues))
            for it in issues:
                print('%-30s %-32s %s' % (it['code'], it['path'], it['message']))
                if it.get('fix'):
                    print('%-30s %-32s fix: %s' % ('', '', it['fix']))
            print('---- %d issue(s): fix the fields above and re-run `plan_tool.py validate`' % len(issues))
    return 0 if not issues else 1


def cmd_hash(a):
    plan = _load(a.plan)
    h = plancheck.plan_hash(plan)
    meta = plan.get('meta') if isinstance(plan.get('meta'), dict) else {}
    old = meta.get('planHash')
    if a.write:
        plan.setdefault('meta', {})['planHash'] = h
        _write(a.plan, plan)
        print('planHash written: %s (was %s)' % (h, old))
    else:
        print(h)
        if old and old != h:
            print('WARNING: meta.planHash is stale (%s); run with --write' % old, file=sys.stderr)
    return 0


def cmd_inspect_devices(a):
    """plan_tool inspect-devices --plan <plan.json> --out geom.json : inspect every part's device geometry."""
    import device_tool
    plan = _load(a.plan)
    parts = plan.get('parts') or []
    if not parts:
        print(json.dumps({'ok': False, 'error': {'code': 'CLI_USAGE', 'message': 'plan has no parts to inspect'}}, ensure_ascii=False))
        return 2
    reqs = [{'ref': str(p.get('ref')), 'lcsc': str(p.get('lcsc') or ''), 'x': p.get('x', 0), 'y': p.get('y', 0), 'rot': p.get('rot', 0)} for p in parts]
    eda = device_tool._make_eda(a)
    res = device_tool.inspect_devices(eda, reqs, allow_scratch=a.allow_scratch, scratch_page=a.scratch_page, method=a.method)
    res['plan'] = os.path.abspath(a.plan)
    if a.out:
        device_tool._save(a.out, res)
        print('geometry -> %s' % a.out)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if res['blocked']:
        print('\nBLOCKED (%d): %s' % (len(res['blocked']), '; '.join('%s %s: %s' % (b.get('ref'), b.get('code'), b.get('reason')) for b in res['blocked']))[:700])
        return 1
    return 0


def cmd_frame_apply_fixture(a):
    """Stamp the DOCUMENTED TEST fixture frame fields into a plan (pageBounds/keepouts/frameVerified/frameEvidence)."""
    from lib import frame as _frame
    plan = _load(a.plan)
    fx = _load(a.fixture)
    ev = _frame.evidence_for(plan, fx.get('id') or fx.get('fixtureId') or 'TEST_FIXTURE',
                             'fixture:' + os.path.basename(a.fixture),
                             evidence_level=fx.get('evidenceLevel') or 'TEST_FIXTURE',
                             inspected_at=fx.get('generatedAt') or fx.get('at') or '',
                             extra={'verifiedOnRealPage': bool(fx.get('provenance', {}).get('verifiedOnRealPage')),
                                    'note': 'TEST FIXTURE — NOT a claim about the real page'})
    ev['extraKeepoutsChecked'] = fx.get('extraKeepoutsChecked', True) is True
    out = copy.deepcopy(plan)
    out['pageBounds'] = list(fx['pageBounds'])
    out['keepouts'] = copy.deepcopy(fx['keepouts'])
    out['frameVerified'] = True
    out['frameEvidence'] = ev
    out.setdefault('meta', {})['planHash'] = plancheck.plan_hash(out)
    dst = a.out or a.plan
    _write(dst, out)
    issues, stats = plancheck.validate_plan(out)
    print(json.dumps({'ok': not issues, 'plan': dst, 'fixtureId': fx.get('id'), 'evidenceLevel': fx.get('evidenceLevel'),
                      'pageBounds': out['pageBounds'], 'keepouts': out['keepouts'],
                      'planHash': out['meta']['planHash'], 'issueCount': len(issues),
                      'frameIssues': stats.get('frameIssues'), 'codes': sorted(set(i['code'] for i in issues))},
                     ensure_ascii=False, indent=1))
    return 0 if not issues else 1


def cmd_fit_layout(a):
    """Minimum rigid translation so all real geometry fits pageBounds + keepouts (no scaling / deletion)."""
    from lib import fit as _fit
    plan = _load(a.plan)
    fitted, rep = _fit.fit_plan(plan)
    rep['sourcePlan'] = os.path.abspath(a.plan)
    if fitted is None:
        if a.report:
            _write(a.report, rep)
        print(json.dumps({'ok': False, 'status': 'BLOCKED', 'reason': rep.get('blockedReason'), 'report': rep}, ensure_ascii=False, indent=1)[:4000])
        return 2
    dst = a.out or a.plan
    _write(dst, fitted)
    rep['fittedPlan'] = os.path.abspath(dst)
    if a.report:
        _write(a.report, rep)
    print(json.dumps({k: rep.get(k) for k in ('ok', 'status', 'shift', 'planHashBefore', 'planHashAfter', 'planHashRecomputed',
                                                'netlistUnchanged', 'relativePositionsPreserved', 'moved', 'after')}, ensure_ascii=False, indent=1))
    print('fitted plan -> %s' % dst)
    return 0


def cmd_render(a):
    """Pre-drawing preview: frame safe area, keepout, parts, pins, wires, label leads, flags, collisions."""
    from lib import render_plan
    plan = _load(a.plan)
    out_png = a.out
    out_svg = a.svg
    if out_png.lower().endswith('.svg') and not out_svg:
        out_svg, out_png = out_png, out_png[:-4] + '.png'
    stats = render_plan.render(plan, out_png, out_svg=out_svg, title=a.title, view=getattr(a, 'view', 'page') or 'page')
    print(json.dumps(stats, ensure_ascii=False, indent=1))
    return 0 if stats.get('focus', False) else 0



def cmd_compact_layout(a):
    """Deterministic block-aware compaction: rigid block translations around the anchor block."""
    from lib import compact as _compact, render_plan
    plan = _load(a.plan)
    newp, rep = _compact.compact_plan(plan, part_gap=a.part_gap, block_gap=a.block_gap, grid=a.grid,
                                      max_occupancy=a.max_occupancy, anchor=a.anchor)
    rep['sourcePlan'] = os.path.abspath(a.plan)
    if newp is None:
        if a.report:
            _write(a.report, rep)
        print(json.dumps({'ok': False, 'status': 'BLOCKED', 'reason': rep.get('blockedReason'),
                          'before': rep.get('before'), 'blockShifts': rep.get('blockShifts')}, ensure_ascii=False, indent=1)[:3500])
        return 2
    dst = a.out or a.plan
    _write(dst, newp)
    rep['compactedPlan'] = os.path.abspath(dst)
    if a.preview_prefix:
        pre = os.path.abspath(a.preview_prefix)
        os.makedirs(os.path.dirname(pre) or '.', exist_ok=True)
        st_b = render_plan.render(plan, pre + '-before.png', out_svg=pre + '-before.svg', title='BEFORE compact-layout', view='page')
        st_a = render_plan.render(newp, pre + '-after.png', out_svg=pre + '-after.svg', title='AFTER compact-layout', view='page')
        rep['preview'] = {'before': st_b['png'], 'after': st_a['png'], 'beforeFrameIssues': st_b['frameIssues'], 'afterFrameIssues': st_a['frameIssues']}
    if a.report:
        _write(a.report, rep)
    print(json.dumps({k: rep.get(k) for k in ('ok', 'status', 'constraints', 'anchorBlock', 'before', 'after', 'planHashBefore',
                                                'planHashAfter', 'planHashRecomputed', 'netlistUnchanged', 'wireTotalLengthBefore',
                                                'wireTotalLengthAfter', 'preview')}, ensure_ascii=False, indent=1)[:3500])
    print('compacted plan -> %s' % dst)
    return 0



def cmd_frame_apply_evidence(a):
    """Stamp a measured frame evidence (frame_tool.py inspect output) into the plan and re-hash."""
    ev = _load(a.evidence)
    pfb = ev.get('planFieldsProduced') if isinstance(ev, dict) else None
    if not pfb:
        print(json.dumps({'ok': False, 'error': 'evidence has no planFieldsProduced (status=%r). Run frame_tool.py inspect first.' % (ev or {}).get('status')}, ensure_ascii=False))
        return 2
    plan = _load(a.plan)
    ev_id = ev.get('identity') or {}
    if str(ev_id.get('projectUuid') or '') != str(plan.get('projectUuid') or '') or str(ev_id.get('pageUuid') or '') != str(plan.get('pageUuid') or ''):
        print(json.dumps({'ok': False, 'error': 'FRAME_EVIDENCE_MISMATCH: evidence is for another project/page (%s/%s)' % (ev_id.get('projectUuid'), ev_id.get('pageUuid'))}, ensure_ascii=False))
        return 2
    out = copy.deepcopy(plan)
    out['pageBounds'] = list(pfb['pageBounds'])
    out['keepouts'] = copy.deepcopy(pfb['keepouts'])
    out['frameVerified'] = True
    fe = copy.deepcopy(pfb.get('frameEvidence') or {})
    fe['evidenceLevel'] = ev.get('evidenceLevel') or fe.get('evidenceLevel')
    fe['verifiedOnRealPage'] = ev.get('verifiedOnRealPage', fe.get('verifiedOnRealPage'))
    if ev.get('measurement'):
        fe['measurement'] = ev['measurement']
    fe['source'] = ev.get('source') or fe.get('source')
    fe['inspectedAt'] = ev.get('generatedAt') or fe.get('inspectedAt')
    out['frameEvidence'] = fe
    out.setdefault('meta', {})['planHash'] = plancheck.plan_hash(out)
    dst = a.out or a.plan
    _write(dst, out)
    issues, stats = plancheck.validate_plan(out, strict_frame=True)
    print(json.dumps({'ok': not issues, 'plan': dst, 'evidenceLevel': fe.get('evidenceLevel'), 'pageBounds': out['pageBounds'],
                      'keepouts': out['keepouts'], 'planHash': out['meta']['planHash'], 'issueCount': len(issues),
                      'codes': sorted(set(i['code'] for i in issues))}, ensure_ascii=False, indent=1))
    return 0 if not issues else 1



def cmd_autoplace(a):
    """v3.7: deterministic pre-routing placement inside the measured safe area (no overlap / no title block / no out-of-frame)."""
    from lib import autoplace as _ap
    plan = _load(a.plan)
    newp, rep = _ap.autoplace(plan, gap=a.gap, margin=a.margin, row_gap=a.row_gap,
                              max_row_width=a.max_row_width)
    if newp is None:
        if a.report:
            _write(a.report, rep)
        print(json.dumps({'ok': False, 'status': 'BLOCKED', 'reason': rep.get('blockedReason'), 'report': rep}, ensure_ascii=False, indent=1)[:3000])
        return 2
    dst = a.out or a.plan
    _write(dst, newp)
    rep['placedPlan'] = os.path.abspath(dst)
    if a.report:
        _write(a.report, rep)
    print(json.dumps({k: rep.get(k) for k in ('ok', 'status', 'planHashBefore', 'planHashAfter', 'validationIssues', 'regions')}, ensure_ascii=False, indent=1))
    print('placed plan -> %s' % dst)
    return 0



def cmd_attach_pin_names(a):
    """v3.16: copy pinName maps from device geometry (geom.json / inspect output) into plan['pinNames']."""
    plan = _load(a.plan)
    g = _load(a.geom)
    dev = g.get('value', {}).get('devices') if isinstance(g.get('value'), dict) else None
    if not dev:
        dev = g.get('devices') if isinstance(g.get('devices'), dict) else {}
    out = copy.deepcopy(plan)
    names = {}
    for q in out.get('parts', []):
        ref = q['ref']
        d = dev.get(ref) or {}
        loc = d.get('local') or d
        pn = loc.get('pinName') if isinstance(loc, dict) else None
        if isinstance(pn, dict) and pn:
            names[ref] = {str(k): str(v) for k, v in pn.items()}
    out['pinNames'] = names
    out.setdefault('meta', {})['planHash'] = plancheck.plan_hash(out)
    dst = a.out or a.plan
    _write(dst, out)
    from lib import elecaudit as _ea
    res = _ea.audit(out)
    print(json.dumps({'ok': res['ok'], 'plan': dst, 'pinNamesParts': len(names), 'status': res['status'],
                      'errors': [{'code': e['code'], 'ref': e.get('ref'), 'message': e.get('message', '')[:160]} for e in res['errors']][:12],
                      'warnings': [w.get('message', '')[:120] for w in res['warnings']][:6],
                      'notes': [n.get('message', '')[:120] for n in res['notes']][:6]}, ensure_ascii=False, indent=1))
    return 0 if res['ok'] else 1



def _rename_designators_map(plan):
    """Compute a rename map for non-standard designators (RA -> R8, RB -> R9 ...)."""
    import re as _re
    prefixes = plancheck.STANDARD_DESIGNATOR_PREFIXES
    parts = plan.get('parts') or []
    used = set(str(q.get('ref')) for q in parts)
    used_by_prefix = {}
    for r in used:
        m = _re.match(r'^([A-Za-z]+)[0-9]+$', r or '')
        if m and m.group(1).upper() in prefixes:
            pre = m.group(1).upper()
            used_by_prefix.setdefault(pre, set()).add(int(r[len(m.group(1)):]))
    mapping = {}
    for q in parts:
        old = str(q.get('ref'))
        if not plancheck.designator_problem(old):
            continue
        up = old.upper()
        pref = None
        for cand in sorted(prefixes, key=len, reverse=True):
            if up.startswith(cand):
                pref = cand
                break
        if pref is None:
            pref = 'U'
        nums = used_by_prefix.setdefault(pref, set())
        n = (max(nums) + 1) if nums else 1
        while ('%s%d' % (pref, n)) in used:
            n += 1
        new = '%s%d' % (pref, n)
        mapping[old] = new
        used.add(new); nums.add(n)
    return mapping


def _apply_designator_rename(plan, mapping):
    """Rename refs everywhere: parts/blocks/batches/labels/nc/pins/bodies/pinRot/pinNames/targetNetlist."""
    out = copy.deepcopy(plan)

    def _r(ref):
        return mapping.get(ref, ref)

    def _rp(key):
        if '.' in key:
            a, b = key.split('.', 1)
            return _r(a) + '.' + b
        return key

    for q in out.get('parts') or []:
        if q.get('ref') in mapping:
            q['ref'] = mapping[q['ref']]
    for b in out.get('blocks') or []:
        if isinstance(b, dict) and isinstance(b.get('refs'), list):
            b['refs'] = [_r(x) for x in b['refs']]
    for b in (out.get('batches', {}) or {}).get('place') or []:
        if isinstance(b, dict) and isinstance(b.get('refs'), list):
            b['refs'] = [_r(x) for x in b['refs']]
    for l in out.get('labels') or []:
        if isinstance(l, dict) and l.get('ref') in mapping:
            l['ref'] = mapping[l['ref']]
    if isinstance(out.get('nc'), list):
        out['nc'] = [_rp(x) for x in out['nc']]
    for key in ('pins', 'bodies', 'pinNames'):
        d = out.get(key)
        if isinstance(d, dict):
            out[key] = {_r(k): v for k, v in d.items()}
    for key in ('pinRot', 'targetNetlist'):
        d = out.get(key)
        if isinstance(d, dict):
            out[key] = {_rp(k): v for k, v in d.items()}
    return out


def cmd_rename_designators(a):
    """v3.25: one-click rename of non-standard designators (RA->R8, RB->R9 ...), syncing every reference."""
    plan = _load(a.plan)
    mapping = _rename_designators_map(plan)
    rep = {'schema': 'rename-designators/1', 'plan': os.path.abspath(a.plan), 'mapping': mapping,
           'blockedBefore': sorted(set(i['code'] for i in plancheck.validate_plan(plan)[0] if i['code'] == 'DESIGNATOR_NONSTANDARD'))}
    if not mapping:
        print(json.dumps({'ok': True, 'status': 'NOTHING_TO_RENAME', 'mapping': {}}, ensure_ascii=False))
        return 0
    out = _apply_designator_rename(plan, mapping)
    out.setdefault('meta', {})['planHash'] = plancheck.plan_hash(out)
    dst = a.out or a.plan
    _write(dst, out)
    iss, st = plancheck.validate_plan(out)
    rep.update({'out': os.path.abspath(dst), 'planHash': out['meta']['planHash'], 'validationIssues': len(iss),
                'codes': sorted(set(i['code'] for i in iss))[:10]})
    if a.report:
        _write(a.report, rep)
    print(json.dumps({'ok': len(iss) == 0, 'status': 'RENAMED' if not iss else 'RENAMED_WITH_ISSUES', 'mapping': mapping,
                      'out': dst, 'planHash': out['meta']['planHash'][:16], 'validationIssues': len(iss),
                      'codes': rep['codes']}, ensure_ascii=False, indent=1))
    return 0 if not iss else 1


def cmd_prepare(a):
    """plan_tool prepare --plan <plan.json> --geometry <geom.json> [--out plan.json] : merge geometry + recompute hash."""
    import device_tool
    plan = _load(a.plan)
    geom = _load(a.geometry)
    newp, rep = device_tool.prepare_plan(plan, geom)
    out = a.out or a.plan
    if newp is None:
        if a.report:
            device_tool._save(a.report, rep)
        print(json.dumps(rep, ensure_ascii=False, indent=1))
        print('\nBLOCKED: geometry not merged; plan not written.')
        return 1
    device_tool._save(out, newp)
    if a.report:
        device_tool._save(a.report, rep)
    print(json.dumps({k: rep[k] for k in ('ok', 'merged', 'planHashBefore', 'planHashAfter', 'validation', 'note')}, ensure_ascii=False, indent=1)[:3000])
    print('plan -> %s' % out)
    return 0


def cmd_check_parts(a):
    """plan_tool check-parts --plan <plan.json> [--out report.json] : real LCSC pre-check for every part."""
    import device_tool
    plan = _load(a.plan)
    parts = plan.get('parts') or []
    lcscs = [(p.get('lcsc') or '') for p in parts]
    eda = None
    if any(device_tool.LCSC_RE.match((x or '').strip()) for x in lcscs):
        eda = device_tool._make_eda(a)
    res = device_tool.check_lcscs(eda, lcscs)
    byref = {p.get('ref'): (p.get('lcsc') or '').strip() for p in parts}
    blocked_by_ref = []
    for b in res['blocked']:
        refs = [r for r, l in byref.items() if l == b.get('lcsc')]
        for r in refs or [None]:
            e = dict(b)
            e['ref'] = r
            blocked_by_ref.append(e)
    res['byRef'] = byref
    res['blocked'] = blocked_by_ref
    res['status'] = 'OK' if not blocked_by_ref else 'BLOCKED'
    res['tool'] = 'plan_tool check-parts'
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, 'w', encoding='utf-8') as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
            f.write('\n')
        print('report -> %s' % a.out)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if blocked_by_ref:
        print('\nBLOCKED (%d): %s' % (len(blocked_by_ref), '; '.join('%s %s %s' % (b.get('ref'), b.get('lcsc'), b.get('code')) for b in blocked_by_ref))[:500])
        return 1
    return 0


def build_pcb_intent(plan):
    """Export peripheral attribution (外围归属) + layout intent (布局意图) for a PCB sandbox (pcb-intent/1)."""
    import datetime
    li = plan.get('layoutIntent') if isinstance(plan.get('layoutIntent'), dict) else {}
    lg = li.get('groups') or {}
    lp = li.get('parts') or {}
    groups = []
    for b in plan.get('blocks') or []:
        bid = b.get('id')
        g = lg.get(bid) or {}
        groups.append({'block': bid, 'refs': list(b.get('refs') or []), 'purpose': b.get('purpose', ''),
                       'role': g.get('role') or b.get('purpose', ''), 'placement': g.get('placement', ''),
                       'priority': g.get('priority', 'medium'), 'notes': g.get('notes', '')})
    parts = []
    for p in plan.get('parts') or []:
        ref = p.get('ref')
        pl = lp.get(ref) or {}
        pins = (plan.get('pins') or {}).get(ref) or {}
        nets = {str(pn): (plan.get('targetNetlist') or {}).get('%s.%s' % (ref, pn), '') for pn in pins}
        parts.append({'ref': ref, 'lcsc': p.get('lcsc'), 'value': p.get('value'), 'x': p.get('x'), 'y': p.get('y'), 'rot': p.get('rot'),
                      'block': p.get('block'), 'nets': nets,
                      'layout': {'near': list(pl.get('near') or []), 'priority': pl.get('priority', 'medium'), 'notes': pl.get('notes', '')}})
    return {'schema': 'pcb-intent/1', 'board': plan.get('board'), 'title': plan.get('title'),
            'projectUuid': plan.get('projectUuid'), 'pageUuid': plan.get('pageUuid'),
            'sourcePlanHash': (plan.get('meta') or {}).get('planHash'),
            'generatedAt': datetime.datetime.now().isoformat(timespec='seconds'),
            'groups': groups, 'parts': parts, 'constraints': list(li.get('constraints') or [])}


def cmd_pcb_intent(a):
    plan = _load(a.plan)
    doc = build_pcb_intent(plan)
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, 'w', encoding='utf-8') as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
            f.write('\n')
        print('pcb-intent -> %s  (groups=%d parts=%d)' % (a.out, len(doc['groups']), len(doc['parts'])))
    else:
        print(json.dumps(doc, ensure_ascii=False, indent=1))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description='plan_tool v3.2.0-rc3 — init / validate / hash / frame / fit-layout / render / inspect-devices / prepare / check-parts / pcb-intent')
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('init'); p.add_argument('--board', required=True); p.add_argument('--out', required=True)
    p.add_argument('--example', action='store_true'); p.add_argument('--force', action='store_true'); p.set_defaults(fn=cmd_init)
    p = sub.add_parser('validate'); p.add_argument('--plan', required=True); p.add_argument('--json', action='store_true')
    p.add_argument('--strict-frame', action='store_true', help='real-EDA strict: require measured frame evidence (TEST_FIXTURE is an error)')
    p.set_defaults(fn=cmd_validate)
    p = sub.add_parser('hash'); p.add_argument('--plan', required=True); p.add_argument('--write', action='store_true'); p.set_defaults(fn=cmd_hash)
    # ---- v3.2 frame / fit-layout / preview
    p = sub.add_parser('frame', help='frame contract helpers (v3.2)'); fsub = p.add_subparsers(dest='frame_cmd', required=True)
    pf = fsub.add_parser('apply-fixture', help='stamp the documented TEST frame fixture (pageBounds/keepouts/frameVerified/frameEvidence)')
    pf.add_argument('--plan', required=True); pf.add_argument('--fixture', required=True)
    pf.add_argument('--out', default=None); pf.add_argument('--report', default=None)
    pf.set_defaults(fn=cmd_frame_apply_fixture)
    pf = fsub.add_parser('apply-evidence', help='stamp a MEASURED frame evidence (frame_tool inspect output) into the plan and re-hash')
    pf.add_argument('--plan', required=True); pf.add_argument('--evidence', required=True); pf.add_argument('--out', default=None)
    pf.set_defaults(fn=cmd_frame_apply_evidence)
    p = sub.add_parser('rename-designators', help='v3.25: one-click rename of non-standard designators (RA->R8, RB->R9 ...) syncing parts/labels/nets/pins/wires')
    p.add_argument('--plan', required=True); p.add_argument('--out', default=None); p.add_argument('--report', default=None)
    p.set_defaults(fn=cmd_rename_designators)
    p = sub.add_parser('attach-pin-names', help='v3.16: copy pinName maps from device geometry into plan.pinNames and run the electrical-semantic audit')
    p.add_argument('--plan', required=True); p.add_argument('--geom', required=True); p.add_argument('--out', default=None)
    p.set_defaults(fn=cmd_attach_pin_names)
    p = sub.add_parser('autoplace', help='v3.7: deterministic placement of all parts inside the measured safe area (body+pin+label+text footprints, gap, no title block)')
    p.add_argument('--plan', required=True); p.add_argument('--out', default=None); p.add_argument('--report', default=None)
    p.add_argument('--gap', type=float, default=36.0); p.add_argument('--margin', type=float, default=14.4); p.add_argument('--row-gap', type=float, default=None)
    p.add_argument('--max-row-width', type=float, default=900.0, help='maximum shelf-row width in plan units; wraps instead of extending indefinitely')
    p.set_defaults(fn=cmd_autoplace)
    p = sub.add_parser('fit-layout', help='minimal rigid translation so bodies/pins/wires/labels/flags fit pageBounds + keepouts')
    p.add_argument('--plan', required=True); p.add_argument('--out', required=True); p.add_argument('--report', default=None)
    p.set_defaults(fn=cmd_fit_layout)
    p = sub.add_parser('compact-layout', help='v3.3 block-aware compaction: rigid block translations around the anchor block (connectivity-preserving)')
    p.add_argument('--plan', required=True); p.add_argument('--out', required=True); p.add_argument('--report', default=None)
    p.add_argument('--part-gap', type=float, default=None); p.add_argument('--block-gap', type=float, default=None)
    p.add_argument('--grid', type=float, default=None); p.add_argument('--max-occupancy', type=float, default=None)
    p.add_argument('--anchor', default=None); p.add_argument('--preview-prefix', default=None)
    p.set_defaults(fn=cmd_compact_layout)
    p = sub.add_parser('render', help='pre-drawing preview PNG (frame safe area, keepout, parts/pins/wires/labels/flags, collision highlight)')
    p.add_argument('--plan', required=True); p.add_argument('--out', required=True); p.add_argument('--svg', default=None)
    p.add_argument('--title', default=None)
    p.add_argument('--view', choices=['page', 'content'], default='page', help='page = whole safe area + keepout (default); content = zoom to geometry')
    p.set_defaults(fn=cmd_render)
    p = sub.add_parser('inspect-devices', help='inspect device geometry for every part in a plan -> geometry JSON')
    p.add_argument('--plan', required=True); p.add_argument('--out', default=None)
    p.add_argument('--method', choices=['auto', 'lib', 'scratch'], default='auto')
    p.add_argument('--allow-scratch', action='store_true'); p.add_argument('--scratch-page', default=None)
    p.add_argument('--session', default=None); p.add_argument('--cli', default=None)
    p.set_defaults(fn=cmd_inspect_devices)
    p = sub.add_parser('prepare', help='merge inspected geometry into a plan, auto batches, recompute planHash')
    p.add_argument('--plan', required=True); p.add_argument('--geometry', required=True)
    p.add_argument('--out', default=None); p.add_argument('--report', default=None)
    p.set_defaults(fn=cmd_prepare)
    p = sub.add_parser('check-parts', help='real LCSC pre-check for every part in a plan (read-only library API)')
    p.add_argument('--plan', required=True); p.add_argument('--out', default=None)
    p.add_argument('--session', default=None); p.add_argument('--cli', default=None)
    p.set_defaults(fn=cmd_check_parts)
    p = sub.add_parser('pcb-intent', help='export peripheral attribution + layout intent for a PCB sandbox (pcb-intent/1)')
    p.add_argument('--plan', required=True); p.add_argument('--out', default=None)
    p.set_defaults(fn=cmd_pcb_intent)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == '__main__':
    sys.exit(main())
