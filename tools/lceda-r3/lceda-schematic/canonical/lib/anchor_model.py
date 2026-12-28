# -*- coding: utf-8 -*-
"""anchor_model.py — net-label anchor model taken from REAL readback (v3.8).

Why: plan/gate used to assume the addNetLabel auto lead is pin + 30.  On LCEDA 4.1.128 (rc9 run
2026-12-18, project 5fb6b560…, page 8fc3edd3…) the real readback shows every label at
direction-dependent offsets (10 right, 30 left): 47/47 labels in final_readback.json.  The old f407/tps readback fixtures
(delivered with rc2, older EDA build) were pin + 30.

So the model is a SET of measured offsets (not a single hard-coded number), each with evidence;
gate/offline checks accept a label anchor if it matches one of the measured offsets for the right
net.  A future EDA version should add its own measured offset via the scratch probe documented in
the task book; unknown offsets are NOT accepted.
"""

# measured on real readbacks (rc9 run, EDA 4.1.128, 47 labels, project 5fb6b560… page 8fc3edd3…):
#   rot 180 (pin pointing left) -> pin + 30   (27 labels)
#   rot 0   (pin pointing right) -> pin + 10  (20 labels)
# legacy rc2 fixtures (f407/tps, older build): every rot -> pin + 30.
# => anchor offset is DIRECTION-DEPENDENT: per-rot measured table; rot 90/270 unmeasured -> legacy 30 only.
LEAD_BY_ROT = {0: [10.0], 180: [30.0], 90: [30.0], 270: [30.0]}
LEAD_LEGACY = [30.0]
OFFSETS = [
    {'lead': 10.0, 'rot': [0], 'edaVersion': '4.1.128', 'evidence': 'rc9 final_readback.json: 20/20 rot-0 labels at pin+10'},
    {'lead': 30.0, 'rot': [180, 90, 270], 'edaVersion': '4.1.128 / legacy', 'evidence': 'rc9: 27/27 rot-180 labels at pin+30; legacy f407/tps fixtures all rot at pin+30'},
]


def _dir(rot):
    return {0: (1.0, 0.0), 90: (0.0, 1.0), 180: (-1.0, 0.0), 270: (0.0, -1.0)}.get(rot, (1.0, 0.0))


def candidate_anchors(plan, label):
    """All measured-model anchors for a plan label: [(lead, x, y), ...]."""
    xy = (plan.get('pins') or {}).get(label.get('ref'), {}).get(label.get('pin'))
    if not (isinstance(xy, (list, tuple)) and len(xy) == 2):
        return []
    rot = (plan.get('pinRot') or {}).get('%s.%s' % (label.get('ref'), label.get('pin')), 0)
    dx, dy = _dir(rot)
    leads = LEAD_BY_ROT.get(rot, LEAD_LEGACY)
    return [(lead, round(xy[0] + lead * dx, 3), round(xy[1] + lead * dy, 3)) for lead in leads]


def anchor_for_lead(plan, label, lead):
    xy = (plan.get('pins') or {}).get(label.get('ref'), {}).get(label.get('pin'))
    rot = (plan.get('pinRot') or {}).get('%s.%s' % (label.get('ref'), label.get('pin')), 0)
    dx, dy = _dir(rot)
    return (round(xy[0] + lead * dx, 3), round(xy[1] + lead * dy, 3))


# measured per-rot lead on EDA 4.1.128 (rc9 run).  Plans may carry meta.labelLeadByRot
# (e.g. {0: 10, 180: 30}) to opt into this model; plans without it keep the legacy 30.
def lead_for(plan, rot):
    m = (plan.get('meta') or {}).get('labelLeadByRot') if isinstance(plan, dict) else None
    if isinstance(m, dict) and str(rot) in m:
        try:
            return float(m[str(rot)])
        except Exception:
            pass
    return 30.0
