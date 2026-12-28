# -*- coding: utf-8 -*-
"""Unified final gate: programmatic PASS/FAIL for one board."""
import math
from . import textaudit


def _segs_of(pts):
    return [((pts[i], pts[i + 1]), (pts[i + 2], pts[i + 3])) for i in range(0, len(pts) - 3, 2)]


def _seg_covered(a, b, cur):
    """is planned segment a-b fully covered by readback segments cur (list of ((x,y),(x,y)))?"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    if abs(dx) + abs(dy) < 1e-9:
        return True
    iv = []
    for c, d in cur:
        if abs(dx) < 1e-9:
            if abs(c[0] - a[0]) > 0.05 or abs(d[0] - a[0]) > 0.05:
                continue
            lo, hi = min(c[1], d[1]), max(c[1], d[1])
            t0 = (lo - a[1]) / dy; t1 = (hi - a[1]) / dy
        else:
            if abs(c[1] - a[1]) > 0.05 or abs(d[1] - a[1]) > 0.05:
                continue
            lo, hi = min(c[0], d[0]), max(c[0], d[0])
            t0 = (lo - a[0]) / dx; t1 = (hi - a[0]) / dx
        if t0 > t1:
            t0, t1 = t1, t0
        t0 = max(0.0, t0); t1 = min(1.0, t1)
        if t1 > t0:
            iv.append((t0, t1))
    if not iv:
        return False
    iv.sort()
    cover = 0.0
    for t0, t1 in iv:
        if t0 <= cover + 0.05 / max(abs(dx),abs(dy)):
            cover = max(cover, t1)
    return cover >= 1.0 - 0.05 / max(abs(dx),abs(dy))


def evaluate(plan, rb, plan_hash_ok, shots, calcs=None):
    """rb = final readback dict. shots = {'final': path, 'all': [paths]}. calcs = parsed calculations json or None."""
    checks = []

    def add(name, ok, detail=''):
        checks.append({'name': name, 'ok': bool(ok), 'detail': str(detail)[:400]})

    add('plan_hash_matches_build_input', plan_hash_ok, 'planHash=' + str(plan.get('meta', {}).get('planHash', ''))[:16])

    refs = [p['ref'] for p in plan['parts']]
    rp = {p['ref']: p for p in rb.get('parts', [])}
    add('parts_count', len(rp) == len(refs), '%d/%d' % (len(rp), len(refs)))
    bad = []
    for p in plan['parts']:
        q = rp.get(p['ref'])
        if not q:
            bad.append(p['ref'] + ':missing'); continue
        if abs(q['x'] - p['x']) > 0.51 or abs(q['y'] - p['y']) > 0.51 or int(round(float(q['rot']))) != int(p['rot']):
            bad.append('%s@%s,%s,%s' % (p['ref'], q['x'], q['y'], q['rot']))
    add('parts_coords_rot_match_plan', not bad, '; '.join(bad[:8]))

    pf = sorted((round(f['x'], 1), round(f['y'], 1)) for f in plan['flags'])
    rf = sorted((round(f['x'], 1), round(f['y'], 1)) for f in rb.get('flags', []))
    add('flags_count', len(rf) == len(pf), '%d/%d' % (len(rf), len(pf)))
    add('flags_anchors_match_plan', pf == rf, 'plan=%s rb=%s' % (str(pf)[:120], str(rf)[:120]) if pf != rf else '')

    rl = rb.get('labels', [])
    lbad = []
    # v3.8: anchor from REAL readback model (pin+10 measured on EDA 4.1.128; pin+30 legacy fixtures).
    from . import anchor_model as _am
    _matched_lead = {}
    # v3.26: repaired wire stub anchors (net-less stub, see run_eda._label_stub_repair) are valid anchors too
    _repairs = shots.get('label_repairs') if isinstance(shots, dict) else None
    _repairs = _repairs if isinstance(_repairs, list) else []
    _stub_matched = []
    for lab in plan['labels']:
        cands = _am.candidate_anchors(plan, lab)
        hit = None
        for (lead, ex, ey) in cands:
            if any(l['net'] == lab['net'] and abs(l['x'] - ex) < 0.8 and abs(l['y'] - ey) < 0.8 for l in rl):
                hit = lead
                break
        if hit is None and _repairs:
            for rp in _repairs:
                if rp.get('net') == lab['net'] and rp.get('ref') == lab['ref'] and str(rp.get('pin')) == str(lab['pin']):
                    for (lead, ex, ey) in cands:
                        if abs(float(rp.get('x', 1e9)) - ex) < 0.8 and abs(float(rp.get('y', 1e9)) - ey) < 0.8:
                            hit = lead
                            _stub_matched.append('%s@%s.%s' % (lab['net'], lab['ref'], lab['pin']))
                            break
                if hit is not None:
                    break
        if hit is None:
            lbad.append('%s@%s.%s (no readback label of this net at any measured anchor: %s)' % (
                lab['net'], lab['ref'], lab['pin'], [('%g' % c[0], c[1], c[2]) for c in cands]))
        else:
            _matched_lead[hit] = _matched_lead.get(hit, 0) + 1
    # readback `labels` = all "Name" attributes sitting on wires: addNetLabel labels AND wire net-name texts.
    add('labels_match_plan', not lbad, 'plan_labels=%d rb_name_on_wire=%d matchedLead=%s stubMatched=%d %s bad=%s' % (
        len(plan['labels']), len(rl), _matched_lead, len(_stub_matched), _stub_matched[:4], lbad[:6]))

    cur = []
    for w in rb.get('wires', []):
        ln = w.get('line') or []
        for k in range(0, len(ln) - 3, 4):
            cur.append(((ln[k], ln[k + 1]), (ln[k + 2], ln[k + 3])))
    miss = []
    plan_len = 0.0
    for i, w in enumerate(plan['wires']):
        for a, b in _segs_of(w['pts']):
            plan_len += abs(b[0] - a[0]) + abs(b[1] - a[1])
            if not _seg_covered(a, b, cur):
                miss.append('w%d:%s-%s' % (i, a, b))
    # readback 的导线含 addNetLabel 自动生成的 30 长引线（每个 label 一条）→ 计划总长要加上 30 x labels
    plan_len += 30.0 * len(plan.get('labels', []))  # observed readback wire total = 30 per label (rc9: 1410 = 30*47)
    rb_len = sum(abs(d[0] - c[0]) + abs(d[1] - c[1]) for c, d in cur)
    add('wires_cover_plan', not miss, 'missing=%s' % str(miss[:5]) if miss else '')
    add('wire_total_length_match', abs(rb_len - plan_len) <= 1.0, 'plan=%.0f rb=%.0f' % (plan_len, rb_len))

    nc_plan = sorted(plan['nc'])
    nc_rb = sorted('%s.%s' % (r, pn) for r, pm in rb.get('pins', {}).items() for pn, q in pm.items() if q.get('nc'))
    add('nc_list_matches_plan', nc_plan == nc_rb, 'plan=%d rb=%d diff=%s' % (len(nc_plan), len(nc_rb), str([x for x in nc_plan if x not in set(nc_rb)] + [x for x in nc_rb if x not in set(nc_plan)])[:80]))

    av = ['missing attr state '+r for r in plan['pins'] if r not in (rb.get('attrs') or {})]
    no_value = []
    for r, a in (rb.get('attrs') or {}).items():
        if a.get('value') is None:
            # symbol has no "Value" attribute at all (IC / connector / diode symbols in this library) -> only Name must be hidden
            no_value.append(r)
            if not a.get('name') or a.get('nameVisible') is not (plan.get('wireMode')=='tree-v1'):
                av.append('%s(noValue):name=%s/%s' % (r, a.get('name'), a.get('nameVisible')))
            continue
        if a.get('name') != a.get('value') or a.get('nameVisible') is not False or a.get('valueVisible') is not True:
            av.append('%s:%s/%s' % (r, a.get('name'), a.get('value')))
    add('attrs_name_eq_value_hidden_value_shown', not av, '; '.join(av[:6]) + (' | no-Value-attr parts: %s' % ','.join(sorted(no_value)) if no_value else ''))

    # netlist diff
    nl = rb.get('netlist') or {}
    diffs = []
    for k, tv in plan['targetNetlist'].items():
        ref, pn = k.split('.', 1)
        act = (nl.get(ref) or {}).get(pn, '')
        if str(act) != str(tv):
            diffs.append('%s:%s->%s' % (k, tv, act))
    add('netlist_diff_zero', not diffs, 'diffs=%d %s' % (len(diffs), str(diffs[:8])))

    drc = rb.get('drc') or {}
    add('drc_zero', drc.get('total') == 0, str(drc.get('rules'))[:200])
    lint = rb.get('lint') or {}
    # v3.22 (user decision): TEXT-COLLISION lint findings are warnings, not failures (they are not electrical).
    # Any other lint rule still fails lint_zero.  DRC (drc_zero/drc_classified) is NOT relaxed.
    _TEXT_RULES = ('LBL-LBL', 'LBL-ATTR', 'ATTR-PIN', 'LBL-PIN', 'ATTR-ATTR', 'LBL-ATTR-PIN', 'TEXT-OVERLAP', 'LBL-SYM')
    def _nrm(r):
        return str(r or '').upper().replace('_', '-').replace(' ', '')
    _lint_findings = lint.get('findings') or []
    _text_findings = [f for f in _lint_findings if _nrm(f.get('rule')) in _TEXT_RULES]
    _text_only = bool(lint.get('total', 0)) and len(_text_findings) == int(lint.get('total', 0) or 0) == len(_lint_findings)
    textCollisionWarnings = [{'rule': f.get('rule'), 'message': str(f.get('message', ''))[:160], 'refs': f.get('refs')} for f in _text_findings] if _text_only else []
    # rc27.3 (Codex P0 hard gate): text collisions are NO LONGER warnings only.  Any lint finding,
    # including the text rules (LBL-LBL / LBL-ATTR / ATTR-PIN / ...), blocks lint_zero.
    add('lint_zero', lint.get('total') == 0, str(lint.get('counts'))[:200] + ('  [text-collision -> HARD FAIL since rc27.3]' if _text_only else ''))
    # v3.10 DrcClassifier: FATAL / INTERMEDIATE_EXPECTED / WARNING / UNKNOWN (rule-name-agnostic, evidence-based)
    from . import drcclass as _drcclass
    _netlist_ok = not diffs
    _cls = _drcclass.classify_final(plan, drc, _netlist_ok, attrs_ok=(not av))
    _warn_only = bool(drc.get('total', 0)) and not _cls['fatal'] and not _cls['unknown'] and not _cls['intermediate_expected']
    if drc.get('total', 0):
        add('drc_classified', _warn_only, 'fatal=%d warning=%d unknown=%d' % (len(_cls['fatal']), len(_cls['warning']), len(_cls['unknown'])))
    warnings = list(_cls['warning']) if _warn_only else []
    drcClassification = _cls

    ov = textaudit.text_overlaps(rb.get('texts'))
    # rc27.3: real read-back text boxes overlapping is a HARD failure (no more warning-only).
    textOverlapWarnings = list(ov)
    _text_unavailable = (not isinstance(rb.get('texts'), list)) or (len(ov) == 1 and isinstance(ov[0], dict) and ov[0].get('err'))
    if plan.get('wireMode')=='tree-v1' and not _text_unavailable:
        _text_unavailable = not any(t.get('box') and len(t['box'])==4 and t.get('owner')=='part_attr' for t in rb['texts'])
    add('text_bbox_overlap_zero', (not _text_unavailable) and len(ov) == 0,
        ('overlaps=%d (HARD FAIL since rc27.3): ' % len(ov)) + str(ov[:6])[:260]
        if not _text_unavailable else 'texts unavailable in readback -> cannot prove zero text overlap (HARD FAIL)')

    add('final_screenshot_exists', bool(shots.get('final')) and shots.get('final_size', 0) > 5000,
        '%s (%s bytes)' % (shots.get('final'), shots.get('final_size')))
    nb = shots.get('final_nonblank')
    add('final_screenshot_nonblank', bool(nb), 'final screenshot variance/pixels non-blank: %s' % str(nb))
    _fast_no_block_shots = bool(shots.get('fast_no_block_shots'))
    add('batch_screenshots_exist', len(shots.get('all') or []) >= 3 or _fast_no_block_shots, 'n=%d%s' % (len(shots.get('all') or []), '  [fast mode: block screenshots not expected -> non-blocking]' if _fast_no_block_shots else ''))

    # rc27.3 (Codex P0): unified geometry/clearance hard gate (same engine as plancheck).
    try:
        from . import geometry_engine as _ge
        _gq = _ge.audit(plan)
        _gq_ok = bool(_gq.get('ok'))
        add('geometry_clearance_pass', _gq_ok,
            'issues=%d notices=%d %s' % (_gq.get('issueCount', 0), _gq.get('noticeCount', 0),
                                          [i.get('code') + ':' + str(i.get('objects')) for i in _gq.get('issues', [])[:4]]))
        _gq_obj = _gq
    except Exception as _ge_err:  # pragma: no cover - defensive
        add('geometry_clearance_pass', False, 'geometry engine crashed: %s' % str(_ge_err)[:160])
        _gq_obj = {'ok': False, 'issues': [], 'issueCount': 0, 'notices': [], 'noticeCount': 0}
    from .design_review import review
    design=review(plan)
    blocked = list(design['blockedIds'])
    if calcs:
        for it in calcs.get('items', []):
            if str(it.get('status', '')).upper() == 'BLOCKED':
                blocked.append(it.get('id'))
    for b in (plan.get('blocked') or []):
        bid = b.get('id') if isinstance(b, dict) else str(b)
        if bid and bid not in blocked:
            blocked.append(bid)
    # v3.16: split acceptance states (field-review feedback: DRAWING / NETLIST / ELECTRICAL_REVIEW / VISUAL)
    _draw_names = ['labels_match_plan', 'wires_cover_plan', 'wire_total_length_match', 'nc_list_matches_plan',
                   'attrs_name_eq_value_hidden_value_shown', 'text_bbox_overlap_zero']
    _vis_names = ['final_screenshot_exists', 'final_screenshot_nonblank', 'batch_screenshots_exist']
    _by = {c['name']: c['ok'] for c in checks}
    _elec = None
    _elec_unverified = []
    if isinstance(plan.get('pinNames'), dict) and plan.get('pinNames'):
        from . import elecaudit as _ea
        _elec = _ea.audit(plan)
        # unresolved net roles stay UNVERIFIED (never guessed): carry them into `blocked` so the
        # gate returns PASS_WITH_BLOCKED -> productStatus COMPLETE_WITH_BLOCKED (never COMPLETE).
        _elec_unverified = list(_elec.get('unverified') or [])
        for _u in _elec_unverified:
            _bid = 'ELEC_POLARITY_UNVERIFIED:' + str(_u.get('ref') or '?')
            if _bid not in blocked:
                blocked.append(_bid)
        add('electrical_review_pass', _elec['ok'], 'errors=%d warnings=%d notes=%d %s' % (
            len(_elec['errors']), len(_elec['warnings']), len(_elec['notes']),
            [e.get('code') + ':' + str(e.get('ref')) for e in _elec['errors']][:6]))
        _by['electrical_review_pass'] = _elec['ok']
    else:
        add('electrical_review_pin_names', True, 'NOT_RUN: plan.pinNames absent -> ELECTRICAL_REVIEW_PASS cannot be claimed')
        _by['electrical_review_pin_names'] = True
    acceptance = {
        'DRAWING_PASS': all(_by.get(n, False) for n in _draw_names),
        'NETLIST_PASS': bool(_by.get('netlist_diff_zero')),
        'ELECTRICAL_REVIEW_PASS': (bool(_elec['ok']) if _elec is not None else None),
        'VISUAL_PASS': all(_by.get(n, False) for n in _vis_names),
        'ELECTRICAL_REVIEW_STATUS': (_elec['status'] if _elec is not None else 'BLOCKED_NO_PIN_NAMES'),
        'GEOMETRY_PASS': bool(_by.get('geometry_clearance_pass')),
    }
    acceptance['DESIGN_REVIEW_STATUS']=design['status']
    if design['blockedIds']:
        # Keep the execution checks independent. A basic drawing check must
        # never be reported as a successful design review when blocked.
        acceptance.update(ELECTRICAL_REVIEW_PASS=False,ELECTRICAL_REVIEW_STATUS='BLOCKED')
        for check in checks:
            if check['name']=='electrical_review_pass':
                _by['electrical_basic_checks_pass']=_by.pop('electrical_review_pass')
                check['name']='electrical_basic_checks_pass'
                check['detail']+='; design review BLOCKED, see designReview'
    # v3.24 (#2): the DRC style-warning downgrade depends ONLY on ELECTRICAL checks.
    #   Electrical set: netlist_diff_zero, nc_list_matches_plan, electrical_review_pass (if present).
    #   Non-electrical failures (label anchor / screenshot / text) must NOT prevent the downgrade of drc_zero.
    _elec_names = [n for n in ('netlist_diff_zero', 'nc_list_matches_plan', 'electrical_review_pass', 'electrical_basic_checks_pass') if any(c['name'] == n for c in checks)]
    _electrical_ok = all(_by.get(n) is True for n in _elec_names) and len(_elec_names) >= 1
    _drc_downgraded = bool(_warn_only and _electrical_ok)
    if _drc_downgraded:
        for c in checks:
            if c['name'] == 'drc_zero':
                c['downgraded'] = True
                c['detail'] = 'DOWNGRADED to WARNING via DrcClassifier: style-only %s; basic checks passed (%s)' % (
                    [w.get('rule') for w in warnings], ','.join(_elec_names))
                c['ok'] = True
                break
        _by['drc_zero'] = True
    overall_pass = all(c['ok'] for c in checks)
    if design['blockedIds']:
        checks.append(dict(name='electrical_review_pass',scope='product',ok=False,
                           detail='ELEC_INCOMPLETE '+', '.join(design['blockedIds'])[:360]))
    if overall_pass and blocked:
        status = 'PASS_WITH_BLOCKED'
    elif overall_pass and _warn_only:
        status = 'PASS_WITH_WARNINGS'
    elif overall_pass:
        status = 'PASS'
    else:
        status = 'FAIL'
    return {'board': plan.get('board'), 'status': status, 'drawing_gate_pass': overall_pass,
            'selection_blocked': blocked, 'selection_status': 'BLOCKED' if blocked else ('PASS' if (calcs or plan.get('blocked') is not None) else 'NOT_CHECKED'),
            'checks': checks, 'drcClassification': drcClassification, 'warnings': warnings,
            'designReview':design, 'acceptance': acceptance, 'elecaudit': (_elec if _elec is not None else None),
            'electricalUnverified': _elec_unverified,
            'geometryEngine': {'ok': bool(_gq_obj.get('ok')), 'issueCount': _gq_obj.get('issueCount', 0),
                               'noticeCount': _gq_obj.get('noticeCount', 0),
                               'notices': _gq_obj.get('notices', [])[:50], 'thresholds': _gq_obj.get('thresholds')},
            'textCollisionWarnings': textCollisionWarnings if _text_only else [], 'textOverlapWarnings': textOverlapWarnings}
