# -*- coding: utf-8 -*-
"""elecaudit.py — electrical-semantic audit using pinName + a local net-role graph.

v3.27.3-rc27-geometry-hardgate: net-role graph (GROUND / SUPPLY / OPEN_DRAIN_SINK / SWITCH_NODE / UNKNOWN).
  * SUPPLY seed = rail-ish net name (VIN/VCC/VDD/VBUS/5V/3V3/12V/24V/VOUT ...);
  * SUPPLY propagates ONLY through an ordinary two-pin resistor (never C / diode / MOSFET / IC);
  * CHRG/STDBY/... open-drain status pins mark their net OPEN_DRAIN_SINK;
  * LED A->SUPPLY and K->OPEN_DRAIN_SINK|GROUND is POLARITY_OK; A on the sink/supply side reversed
    is POLARITY_REVERSED; otherwise POLARITY_UNVERIFIED (never guessed; gate -> PASS_WITH_BLOCKED).
  * role graph is built once per plan signature and cached (elecaudit.role_graph_stats()).

RC9 read pinName (A/K, TEMP, CE, BAT, CHRG ...) but only used it to draw pins; it never checked
electrical meaning, so "LED pins shorted" / "LED A-K reversed" got DRC=PASS, netlist=PASS.

Rules (generic, evidence-based; no device is exempted silently):
  * POSSIBLE_DEVICE_SHORT  : two pins of the same part on the same net (any 2-pin part, incl. LED/diode/R/F/L/C).
  * POLARITY_REVERSED      : diode/LED with pinName A/K (or A/C) placed the wrong way round:
        - anode on a ground-ish net and cathode not  -> reversed
        - cathode on a switch-node-ish net (SW/LX/PH) and anode on a supply/output rail -> reversed
  * POLARITY_UNVERIFIED    : pin names present but net roles do not allow a decision (warning, shown).
  * GROUND_PIN_NOT_GROUND  : pin named GND/VSS/EP/EPAD/THERMAL/PAD not on a ground-ish net.
  * NC_PIN_CONNECTED       : pin named NC connected to a net, or not listed in plan.nc.
  * ENABLE_TIED_OFF        : pin named EN/CE/SHDN tied directly to a ground-ish net (device disabled).
  * SUPPLY_PIN_ON_GROUND   : pin named VIN/VCC/VDD/VBUS/IN tied directly to a ground-ish net.
  * NOTES                  : e.g. TEMP tied to GND -> temperature sensing disabled (must be stated).
"""
import json
import re
from collections import OrderedDict

GROUND_RE = ('GND', 'VSS', 'AGND', 'PGND', 'DGND', '0V')
SWITCH_RE = ('SW', 'LX', 'PH', 'SWITCH', 'SW_NODE')
RAIL_RE = ('VOUT', 'OUT', 'VCC', 'VDD', 'VBUS', 'VIN', '3V3', '5V', '12V', '24V', '+')

GROUND_PINS = {'GND', 'VSS', 'VEE', 'AGND', 'PGND', 'DGND', 'GNDA', 'GNDD', 'SGND', 'EP', 'EPAD', 'THERMAL', 'PAD', 'EXP', '0V'}
ENABLE_PINS = {'EN', 'CE', 'SHDN', 'SHDN#', 'EN/UVLO', 'UVLO', 'RUN', 'ON'}
SUPPLY_PINS = {'VIN', 'VCC', 'VDD', 'VBUS', 'IN', 'VCCA', 'VCCB', 'VDDIO'}
TEMP_PINS = {'TEMP', 'NTC', 'TS'}

# Only the charger-status pin contract explicitly supported by this RC is inferred from pinName.
# INT/IRQ/ALERT/STAT/PG/etc. are NOT universally open-drain: without device evidence they stay UNKNOWN.
OPEN_DRAIN_PINS = {'CHRG', 'STDBY'}

ROLE_GROUND = 'GROUND'
ROLE_SUPPLY = 'SUPPLY'
ROLE_SINK = 'OPEN_DRAIN_SINK'
ROLE_SWITCH = 'SWITCH_NODE'
ROLE_UNKNOWN = 'UNKNOWN'

_LED_COLOR_RE = re.compile(r'(?:^|[^A-Za-z])(RED|GREEN|BLUE|YELLOW|WHITE|ORANGE|AMBER|PURPLE|VIOLET|PINK|CYAN|RGBW?|WRGB)(?:[^A-Za-z]|$)', re.I)


def _is_ground(net):
    u = str(net or '').upper()
    return any(g == u or u.startswith(g + '_') or u.endswith('_' + g) or g in u.replace('_', '') for g in GROUND_RE)


def _is_switch(net):
    u = str(net or '').upper()
    return any(s == u or u.startswith(s) or ('_' + s) in u for s in SWITCH_RE)


def _is_rail(net):
    u = str(net or '').upper()
    return any(r in u for r in RAIL_RE)


_SUPPLY_EXACT = {'VIN', 'VCC', 'VDD', 'VBUS', 'VOUT', 'VSYS', 'VBAT', 'VPP', 'VDDIO', 'VDDA',
                 'AVCC', 'AVDD', 'DVCC', 'DVDD', '3V3', '5V', '12V', '24V', '9V', '6V', '15V', '48V',
                 '1V8', '2V5', '1V2', '1V1', '5V0', '3V30', '3V3A'}
_SUPPLY_PREFIXES = ('VIN', 'VCC', 'VDD', 'VBUS', 'VOUT', 'VSYS', 'VBAT', 'VPP', 'AVCC', 'AVDD', 'DVCC', 'DVDD')


def _is_supply_name(net):
    """Direct supply-rail name only (more precise than _is_rail which also catches any 'OUT').

    VIN / VCC / VDD / VBUS / 5V / 3V3 / 12V / 24V / VOUT, incl. VIN_5V / VOUT12 / 5VCHGL style prefixes.
    A 555 'OUT' signal net is deliberately NOT a supply seed (it is only SUPPLY after a resistor path
    from a real supply, if any).
    """
    u = str(net or '').upper().strip()
    if not u or _is_ground(u):
        return False
    if u in _SUPPLY_EXACT:
        return True
    for tok in re.split(r'[^A-Z0-9]+', u):
        if tok in _SUPPLY_EXACT:
            return True
    for p in _SUPPLY_PREFIXES:
        if u.startswith(p) and len(u) > len(p):
            rest = u[len(p):]
            if rest[0].isdigit() or rest[0] in '_-./+':
                return True
    if re.match(r'^(3V3|5V|12V|24V|9V|6V|15V|48V|1V8|2V5|1V2)', u) and len(u) > 2:
        return True
    return False


def _rank(net):
    if _is_ground(net):
        return 0
    if _is_rail(net):
        return 2
    return 1


def _net_of(pin_net):
    return pin_net if pin_net else None


def _is_open_drain_pin(name):
    """CHRG / STDBY / PG ... (also tolerate #, / or trailing N active-low spellings)."""
    n = re.sub(r'[^A-Z0-9]', '', str(name or '').upper())
    if not n:
        return False
    if n in OPEN_DRAIN_PINS:
        return True
    if n.endswith('N') and n[:-1] in OPEN_DRAIN_PINS:
        return True
    return False


def _looks_like_led(ref, value):
    """LEDs in real plans are not always labelled with the literal 'LED' (e.g. KT-0603Y Yellow)."""
    v = str(value or '')
    if 'LED' in v.upper() or '发光' in v:
        return True
    if _LED_COLOR_RE.search(v):
        return True
    if re.match(r'^LED\d+$', str(ref or '').upper()):
        return True
    return False


_ROLE_CACHE = OrderedDict()       # signature -> role graph (small LRU; graph is read-only)
_ROLE_CACHE_MAX = 32
_ROLE_BUILD_COUNT = 0
_ROLE_CACHE_HITS = 0


def role_graph_stats():
    """Observability for tests/perf: how many graphs were actually built vs served from cache."""
    return {'builds': _ROLE_BUILD_COUNT, 'cacheHits': _ROLE_CACHE_HITS, 'cached': len(_ROLE_CACHE)}


def clear_role_cache():
    global _ROLE_BUILD_COUNT, _ROLE_CACHE_HITS
    _ROLE_CACHE.clear()
    _ROLE_BUILD_COUNT = 0
    _ROLE_CACHE_HITS = 0


def _role_signature(plan):
    """Cheap content signature: same plan content -> same graph; edited plan -> rebuilt."""
    try:
        parts = plan.get('parts') or []
        pins = plan.get('pins') or {}
        pin_counts = {}
        if isinstance(pins, dict):
            for r, pm in pins.items():
                pin_counts[str(r)] = len(pm) if hasattr(pm, '__len__') else 0
        data = {
            'netlist': plan.get('targetNetlist') or {},
            'pinNames': plan.get('pinNames') or {},
            'parts': [[q.get('ref'), q.get('value'), q.get('name')] for q in parts if isinstance(q, dict)],
            'pinCounts': pin_counts,
        }
        return json.dumps(data, sort_keys=True, ensure_ascii=False, default=str)
    except Exception:
        return None


def build_role_graph(plan):
    """Return the plan-local net-role graph (cached by content signature).

    Graph: {'roles': {net: ROLE}, 'evidence': {net: [ {role, via, ...} ]},
            'resistances': [...], 'counts': {...}}
    Only a normal two-pin resistor (designator R<digits>, exactly two pins) may carry SUPPLY
    from one net to another.  Capacitors, diodes, MOSFETs and ICs never propagate a role.
    """
    global _ROLE_BUILD_COUNT, _ROLE_CACHE_HITS
    sig = _role_signature(plan)
    if sig is not None and sig in _ROLE_CACHE:
        _ROLE_CACHE_HITS += 1
        g = _ROLE_CACHE.pop(sig)
        _ROLE_CACHE[sig] = g
        return g
    g = _build_role_graph_uncached(plan)
    if sig is not None:
        _ROLE_CACHE[sig] = g
        while len(_ROLE_CACHE) > _ROLE_CACHE_MAX:
            _ROLE_CACHE.popitem(last=False)
    _ROLE_BUILD_COUNT += 1
    g['build'] = _ROLE_BUILD_COUNT
    return g


def _build_role_graph_uncached(plan):
    tn = plan.get('targetNetlist') or {}
    pn_map = plan.get('pinNames') or {}
    nets = sorted({str(v) for v in tn.values() if v})
    roles = {n: ROLE_UNKNOWN for n in nets}
    evidence = {n: [] for n in nets}

    def ev(net, role, via, **kw):
        if net not in roles:
            return
        rec = {'role': role, 'via': via}
        rec.update(kw)
        if rec not in evidence[net]:
            evidence[net].append(rec)

    # 1) GROUND by net-name convention.
    for n in nets:
        if _is_ground(n):
            roles[n] = ROLE_GROUND
            ev(n, ROLE_GROUND, 'net-name')

    # 2) SWITCH_NODE by net-name convention (same accepted spellings as the old rectifier rule).
    for n in nets:
        if roles[n] == ROLE_UNKNOWN and _is_switch(n):
            roles[n] = ROLE_SWITCH
            ev(n, ROLE_SWITCH, 'net-name')

    # 3) OPEN_DRAIN_SINK from real pinName values (CHRG/STDBY/...).
    for ref, pins in pn_map.items():
        if not isinstance(pins, dict):
            continue
        for p, pname in pins.items():
            if not _is_open_drain_pin(pname):
                continue
            net = tn.get('%s.%s' % (ref, p))
            if not net:
                continue
            net = str(net)
            if net not in roles:
                roles[net] = ROLE_UNKNOWN
                evidence.setdefault(net, [])
            if roles[net] != ROLE_GROUND:
                roles[net] = ROLE_SINK
                ev(net, ROLE_SINK, 'pinName', ref=str(ref), pin=str(p), pinName=str(pname))

    # 4) SUPPLY seed by direct supply-rail name.
    for n in nets:
        if roles[n] == ROLE_UNKNOWN and _is_supply_name(n):
            roles[n] = ROLE_SUPPLY
            ev(n, ROLE_SUPPLY, 'net-name')

    # 5) SUPPLY propagation: ONLY through ordinary two-pin resistors.
    pins_map = plan.get('pins') if isinstance(plan.get('pins'), dict) else {}
    resistances = []
    for q in plan.get('parts') or []:
        if not isinstance(q, dict):
            continue
        ref = str(q.get('ref') or '')
        if not re.match(r'^R\d+$', ref):
            continue
        pin_names = list((pn_map.get(ref) or {}).keys()) if isinstance(pn_map.get(ref), dict) else []
        pin_geo = list((pins_map.get(ref) or {}).keys()) if isinstance(pins_map.get(ref), dict) else []
        pp = pin_names if pin_names else pin_geo
        if len(pp) != 2:
            continue
        n1 = tn.get('%s.%s' % (ref, pp[0]))
        n2 = tn.get('%s.%s' % (ref, pp[1]))
        if not n1 or not n2 or n1 == n2:
            continue
        n1, n2 = str(n1), str(n2)
        resistances.append({'ref': ref, 'pins': pp, 'nets': [n1, n2]})

    changed = True
    while changed:
        changed = False
        for rr in resistances:
            for a, b in ((rr['nets'][0], rr['nets'][1]), (rr['nets'][1], rr['nets'][0])):
                if roles.get(a) != ROLE_SUPPLY:
                    continue
                if roles.get(b) == ROLE_UNKNOWN:
                    roles[b] = ROLE_SUPPLY
                    ev(b, ROLE_SUPPLY, 'resistor', ref=rr['ref'], viaFrom=a)
                    changed = True
                elif roles.get(b) == ROLE_SUPPLY:
                    # keep supporting evidence even when the net was already named as a rail
                    ev(b, ROLE_SUPPLY, 'resistor', ref=rr['ref'], viaFrom=a)

    return {
        'roles': roles,
        'evidence': evidence,
        'resistances': resistances,
        'counts': {r: sum(1 for v in roles.values() if v == r) for r in (ROLE_GROUND, ROLE_SUPPLY, ROLE_SINK, ROLE_SWITCH, ROLE_UNKNOWN)},
        'classes': [ROLE_GROUND, ROLE_SUPPLY, ROLE_SINK, ROLE_SWITCH, ROLE_UNKNOWN],
    }


def audit(plan):
    """plan must carry plan['pinNames'] = {ref: {pin: name}} (attach from device geometry).

    Returns {'ok', 'status', 'errors', 'warnings', 'notes', 'pinNamesAvailable'}.
    """
    pn_map = plan.get('pinNames')
    res = {'ok': False, 'status': 'BLOCKED_NO_PIN_NAMES', 'errors': [], 'warnings': [], 'notes': [],
           'pinNamesAvailable': bool(pn_map)}
    if not isinstance(pn_map, dict) or not pn_map:
        res['blockedReason'] = 'NO_PIN_NAMES: attach plan.pinNames from device geometry (lib/devicegeom pinName) before claiming electrical review'
        return res
    graph = build_role_graph(plan)
    roles = graph.get('roles', {})
    tn = plan.get('targetNetlist') or {}
    nc = set(plan.get('nc') or [])
    refs = [q['ref'] for q in plan.get('parts') or []]
    for ref in refs:
        pins = pn_map.get(ref) or {}
        nets = {p: _net_of(tn.get('%s.%s' % (ref, p), '')) for p in pins}
        # 1) two-pin device with both pins on the same net -> possible short (LED/diode/R/F/L/C).
        #    (multi-pin ICs may legitimately tie pins, e.g. EN+IN on VIN -> not flagged here)
        if len(pins) == 2:
            ps = list(pins)
            n1, n2 = nets.get(ps[0]), nets.get(ps[1])
            if n1 and n1 == n2:
                res['errors'].append({'code': 'POSSIBLE_DEVICE_SHORT', 'ref': ref, 'pins': ps, 'net': n1,
                                      'message': '%s pins %s are both on net %s -> device shorted/bypassed' % (ref, ps, n1)})
        # 2) diode / LED polarity (pinName A=anode, K/C=cathode)
        an = [p for p, n in pins.items() if str(n).upper() in ('A', 'ANODE')]
        ca = [p for p, n in pins.items() if str(n).upper() in ('K', 'C', 'CATHODE', 'NCATHODE')]
        if len(an) == 1 and len(ca) == 1:
            a_net = nets.get(an[0]); k_net = nets.get(ca[0])
            val = (str(next((q.get('value') or '' for q in plan.get('parts') or [] if q.get('ref') == ref), '')) + ' ' +
                   str(next((q.get('name') or '' for q in plan.get('parts') or [] if q.get('ref') == ref), ''))).upper()
            is_led = _looks_like_led(ref, val)
            is_clamp = any(t in val for t in ('TVS', 'SMAJ', 'SMBJ', 'SMCJ', 'ZENER', 'BZX', 'MMSZ', '1N47', '1N53', 'ESD'))
            rec = {'ref': ref, 'anode_pin': an[0], 'anode_net': a_net, 'cathode_pin': ca[0], 'cathode_net': k_net,
                   'is_led': is_led, 'is_clamp': is_clamp}
            if a_net and k_net:
                if is_clamp:
                    # TVS/Zener clamp: normally reverse-biased -> cathode on the rail, anode to ground.
                    if _is_ground(a_net) and not _is_ground(k_net):
                        rec.update(code='POLARITY_OK', message='%s clamp: cathode on %s, anode on %s (reverse-biased) OK' % (ref, k_net, a_net))
                        res['notes'].append(rec)
                    elif _is_ground(k_net) and not _is_ground(a_net):
                        rec.update(code='POLARITY_REVERSED', message='%s clamp: cathode on ground %s, anode on %s -> forward/reversed' % (ref, k_net, a_net))
                        res['errors'].append(rec)
                    else:
                        rec.update(code='POLARITY_UNVERIFIED', message='%s clamp: cannot tell orientation from nets %s/%s' % (ref, a_net, k_net))
                        res['warnings'].append(rec)
                elif is_led:
                    # v3.27.3-rc27-geometry-hardgate: decide from the net-role graph (supply via resistor / open-drain sink).
                    a_role = roles.get(a_net, ROLE_UNKNOWN)
                    k_role = roles.get(k_net, ROLE_UNKNOWN)
                    rec.update(anode_role=a_role, cathode_role=k_role)
                    if a_role == ROLE_GROUND and k_role != ROLE_GROUND:
                        rec.update(code='POLARITY_REVERSED', message='LED %s anode on ground %s while cathode on %s -> reversed' % (ref, a_net, k_net))
                        res['errors'].append(rec)
                    elif a_role == ROLE_SINK and k_role == ROLE_SUPPLY:
                        rec.update(code='POLARITY_REVERSED', message='LED %s: anode on open-drain sink net %s while cathode on supply-side net %s -> reversed (supply side must be A)' % (ref, a_net, k_net))
                        res['errors'].append(rec)
                    elif a_role == ROLE_SUPPLY and k_role in (ROLE_SINK, ROLE_GROUND):
                        rec.update(code='POLARITY_OK', message='LED %s A(%s)->%s [%s] K(%s)->%s [%s]' % (ref, an[0], a_net, a_role, ca[0], k_net, k_role))
                        res['notes'].append(rec)
                    else:
                        # A=SUPPLY with K=GROUND/SINK is handled above.  Any other combination
                        # contains an unknown or unsupported role and must remain UNVERIFIED.
                        # In particular, A=UNKNOWN and K=GROUND is not evidence of a high side.
                        rec.update(code='POLARITY_UNVERIFIED', message='LED %s: net roles do not decide orientation (A=%s [%s], K=%s [%s]) - confirm against datasheet' % (ref, a_net, a_role, k_net, k_role))
                        res['warnings'].append(rec)
                else:
                    # rectifier: correct = anode on switch node, cathode on a rail; reversed = the opposite.
                    if _is_switch(a_net) and _is_rail(k_net):
                        rec.update(code='POLARITY_OK', message='%s rectifier: anode on switch node %s, cathode on rail %s OK' % (ref, a_net, k_net))
                        res['notes'].append(rec)
                    elif _is_switch(k_net) and _is_rail(a_net):
                        rec.update(code='POLARITY_REVERSED', message='%s cathode on switch node %s while anode on rail %s -> rectifier reversed' % (ref, k_net, a_net))
                        res['errors'].append(rec)
                    else:
                        rec.update(code='POLARITY_UNVERIFIED', message='%s diode: orientation not determinable from net names (%s/%s) - confirm against datasheet' % (ref, a_net, k_net))
                        res['warnings'].append(rec)
            else:
                rec.update(code='POLARITY_UNVERIFIED', message='%s diode/LED has an unconnected A/K pin (anode=%s cathode=%s)' % (ref, a_net, k_net))
                res['warnings'].append(rec)
        # 3) pinName role checks
        for p, n in pins.items():
            name = str(n or '').upper()
            net = nets.get(p) or ''
            if name in GROUND_PINS and not _is_ground(net):
                res['errors'].append({'code': 'GROUND_PIN_NOT_GROUND', 'ref': ref, 'pin': p, 'pinName': n, 'net': net,
                                      'message': '%s.%s (%s) is not on a ground-ish net (net=%r)' % (ref, p, n, net)})
            if name == 'NC':
                if ('%s.%s' % (ref, p)) not in nc:
                    res['errors'].append({'code': 'NC_PIN_CONNECTED', 'ref': ref, 'pin': p, 'pinName': n, 'net': net,
                                          'message': '%s.%s pinName NC is not marked NC in plan.nc (net=%r)' % (ref, p, net)})
            elif ('%s.%s' % (ref, p)) in nc and not _is_ground(net) and n:
                # unused named pin (e.g. connector SBU/Dp/Dn) marked NC: allowed, but take note
                res['notes'].append({'code': 'NAMED_PIN_MARKED_NC', 'ref': ref, 'pin': p, 'pinName': n,
                                     'message': '%s.%s (%s) marked NC (unused connector pin) - confirm intended' % (ref, p, n)})
            if name in ENABLE_PINS and net and _is_ground(net):
                res['errors'].append({'code': 'ENABLE_TIED_OFF', 'ref': ref, 'pin': p, 'pinName': n, 'net': net,
                                      'message': '%s.%s (%s) tied to ground net %s -> device disabled' % (ref, p, n, net)})
            if name in SUPPLY_PINS and net and _is_ground(net):
                res['errors'].append({'code': 'SUPPLY_PIN_ON_GROUND', 'ref': ref, 'pin': p, 'pinName': n, 'net': net,
                                      'message': '%s.%s (%s) supply pin tied to ground net %s' % (ref, p, n, net)})
            if name in TEMP_PINS and net and _is_ground(net):
                res['notes'].append({'code': 'TEMP_DISABLED', 'ref': ref, 'pin': p, 'pinName': n, 'net': net,
                                     'message': '%s.%s (%s) tied to %s -> temperature sensing disabled (must be stated in the design notes)' % (ref, p, n, net)})
    res['ok'] = len(res['errors']) == 0
    res['status'] = 'PASS' if res['ok'] else 'FAIL'
    res['netRoles'] = dict(roles)
    res['roleGraph'] = graph
    res['unverified'] = [w for w in res['warnings'] if str(w.get('code', '')).endswith('UNVERIFIED')]
    return res


def summary(res):
    return {'status': res.get('status'), 'errors': len(res.get('errors', [])), 'warnings': len(res.get('warnings', [])),
            'notes': len(res.get('notes', [])), 'unverified': len(res.get('unverified', [])),
            'codes': sorted(set(e.get('code', '') for e in res.get('errors', [])))}
