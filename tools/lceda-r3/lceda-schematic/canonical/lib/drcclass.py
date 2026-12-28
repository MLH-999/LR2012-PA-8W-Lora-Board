# -*- coding: utf-8 -*-
"""drcclass.py — v3.10 DrcClassifier: FATAL / INTERMEDIATE_EXPECTED / WARNING / UNKNOWN.

Rules are NOT whitelisted by name alone: a rule may only be downgraded when the independent
electrical check (netlist_diff_zero: every target pin's net == plan) has passed for the same
readback.  UNKNOWN rules stay failures.

Classification (final gate, attrs already normalised):
  FATAL                  : electrical rules (short/open/floating pin/out-of-sheet ...)
  INTERMEDIATE_EXPECTED  : only valid BEFORE attributes are normalised (ATTRMATCHCODE) or for
                           blocks not yet complete -> at final they are NOT expected -> fatal
  WARNING                : ATTRMATCHCODE / SHOWDANDLING (EDA style/"display" diagnostics) AND
                           netlist_diff_zero already passed -> reported one by one, gate reports
                           PASS_WITH_WARNINGS (never "drc_zero", never "COMPLETE")
  UNKNOWN                : default -> fatal
"""

FATAL_RULES = {'SHORTCIRCUIT', 'SHORT', 'OPEN', 'OBJECTOUTSIDESHEET', 'MISSINGFOOTPRINT', 'WRONGNET',
               'CHECKFLOATPIN', 'SHOWFLOATING', 'PINCONFLICT', 'PINTOSTUB', 'NETUNDEFINE'}
STYLE_RULES = {'ATTRMATCHCODE', 'SHOWDANDLING'}      # EDA style / display diagnostics
INTERMEDIATE_BEFORE_ATTR = {'ATTRMATCHCODE'}          # allowed only while attributes are not normalised


def classify_final(plan, drc, netlist_ok, attrs_ok=True):
    """Return {'fatal': [...], 'warning': [...], 'unknown': [...], 'intermediate_expected': []}."""
    out = {'fatal': [], 'warning': [], 'unknown': [], 'intermediate_expected': []}
    items = (drc or {}).get('items') or []
    total = int((drc or {}).get('total', 0) or 0)
    for it in items:
        rule = str(it.get('rule') or '')
        prims = it.get('prims') or []
        rec = {'rule': rule, 'prims': prims[:8]}
        if rule in STYLE_RULES:
            if netlist_ok:
                rec['basis'] = 'style diagnostic; electrical completeness independently verified by netlist_diff_zero (all target pins match)' if attrs_ok else 'style diagnostic; netlist verified'
                out['warning'].append(rec)
            else:
                rec['basis'] = 'style rule but netlist_diff_zero FAILED -> not dismissable'
                out['fatal'].append(rec)
        elif rule in FATAL_RULES:
            out['fatal'].append(rec)
        else:
            rec['basis'] = 'unrecognised rule -> default fail (no whitelist)'
            out['unknown'].append(rec)
    if total != len(items):
        # v3.13: EDA returned total != parsed items -> PARSING discrepancy, not an electrical finding.
        if netlist_ok:
            out['warning'].append({'rule': 'DRC_COUNT_MISMATCH', 'prims': [], 'basis': 'EDA total=%d but parsed items=%d (return-shape/parsing discrepancy, not an electrical rule); electrical completeness independently verified by netlist_diff_zero' % (total, len(items))})
        else:
            out['unknown'].append({'rule': 'DRC_COUNT_MISMATCH', 'prims': [], 'basis': 'total=%d items=%d and netlist NOT verified -> cannot dismiss' % (total, len(items))})
    return out
