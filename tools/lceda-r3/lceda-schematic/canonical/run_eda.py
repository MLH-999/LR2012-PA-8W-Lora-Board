#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_eda.py — executor v3.1.0-rc2: generic --plan entry, atomic device-connection tasks,
layered DRC/lint, page safety, checkpoint skip, timeout protocol, unified final gate.

Two entry styles:
  python run_eda.py --plan <path/to/plan.json> --session <id> --out <out> [--fresh --allow-clear]
  python run_eda.py --board {f407,tps,both} [--fresh --allow-clear]        (legacy sample entry)

v3.1 changes vs v3.0.0 (see README.md / 01-本轮修改与审核问题关闭表.md):
  * `--plan` accepts ANY plan JSON path (board/project/schematic/page ids come from the plan);
  * `--fresh` alone no longer clears: clearing requires `--allow-clear` AND the actually-open
    project/page UUIDs must equal the plan's (checked via pageIdentity() before any write);
  * atomic tasks: each 2-pin device is one stage whose sides are written consecutively
    (side1 -> side2 -> one local readback/check -> ONE checkpoint); no "all wires, all flags,
    all labels" sweep; IC pins grouped by target net; label nets grouped; rails grouped;
  * layered DRC: place -> NO DRC; atomic task -> local checks only (netlist + geometry sim +
    geometry lint, NO full DRC); block completion -> ONE full DRC+lint with precise intermediate
    expectation; final -> full DRC+lint with NO whitelist;
  * perf.json: edaWriteInvokes/edaReadInvokes/totalInvokes, fullDrcCalls/fullDrcTriggerStages,
    atomicTaskCount/checkpointCount, closeOpenCount/timeoutCount/recoveryCount,
    placeWall/routeWall/blockCheckWall/ncAttrWall/finalWall/totalWall, llmCallsDuringReplay.
"""
import argparse
import base64
import datetime
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lib.eda import Eda, EdaError          # noqa: E402
from lib import jsgen, gate, atomic, localcheck, plancheck, llmguard   # noqa: E402

EXECUTOR_VERSION = "3.28.2-review"
BOARD_REQUIRED_MESSAGE = '请先创建 PCB，并在原理图与 PCB 之间建立 Board 关联；未写入任何器件。'
DEFAULT_LIMITS = {
    'clearWires': 64, 'clearParts': 64,
    'routeWires': 4, 'routeFlags': 2, 'routeLabels': 2,   # kept for legacy docs / plan sanity
    'ncPins': 16, 'attrParts': 8,
    'atomItems': 8,        # max primitives per atomic-substep invoke / per merged label batch
    'maxRepairsPerBlock': 1,   # POLICY: at most ONE local repair per functional block, then stop
    'mergeLabelAtoms': True,   # merge independent label-only atoms of one block (<=atomItems labels per batch)
    'netBackbone': True,       # v3.4: an atom writing a NAMED wire also writes its whole same-net wire component
    'ncBeforeRoute': True,     # v3.5: NC markers right after placement (before the first block DRC)
    'blockAtoms': True,        # v3.22: DEFAULT fast: ONE atom per function block (all labels/wires in one invoke)
    'attrBeforeBlockDrc': True,  # v3.21: attr normalisation BEFORE the first block DRC (LBL-ATTR/ATTR-PIN fix)
    'checkMode': 'final',      # v3.22: 'final' = NO atom check / NO block DRC (check after all writes); 'block'|'atom' legacy
}


def now():
    return datetime.datetime.now().isoformat(timespec='seconds')


def save_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def load_json(path, default=None):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default


def aggregate(gates):
    products=[g.get('productStatus') for g in gates.values()]
    states=['COMPLETE','COMPLETE_WITH_WARNINGS','COMPLETE_WITH_BLOCKED']
    passed=bool(products) and all(g.get('drawing_gate_pass') for g in gates.values())
    gs=[g.get('status') for g in gates.values()]
    status=('FAIL' if not passed else 'PASS_WITH_BLOCKED' if 'PASS_WITH_BLOCKED' in gs else
            'PASS_WITH_WARNINGS' if 'PASS_WITH_WARNINGS' in gs else 'PASS')
    if passed and all(x in states for x in products):
        product=max(products,key=states.index)
        if status=='PASS_WITH_BLOCKED':product='COMPLETE_WITH_BLOCKED'
    else:product='PARTIAL' if any(x in states+['PARTIAL'] for x in products) else 'FAILED'
    counts={key:products.count(value) for key,value in zip(
        ['complete','completeWithWarnings','completeWithBlocked','partial','failed'],states+['PARTIAL','FAILED'])}
    return dict(status=status,productStatus=product,counts=counts)


def png_nonblank(path):
    """True only if the image loads and is not a blank frame (grey stddev > 3 and width >= 1200).
    Fail-closed: missing/unreadable image or missing Pillow -> False (gate FAIL / exit != 0)."""
    try:
        from PIL import Image, ImageStat
        im = Image.open(path).convert('L')
        st = ImageStat.Stat(im)
        return float(st.stddev[0]) > 3.0 and im.size[0] >= 1200
    except Exception:
        return False


class StageFailure(Exception):
    def __init__(self, code, message, stage=''):
        super().__init__(message)
        self.code = code
        self.message = str(message)[:900]
        self.stage = stage


def prepare_effective_plan(plan, cfg=None):
    """Fail-closed layout preflight: direct LLM plans cannot bypass deterministic placement.

    rc27 stable-fix: default is the functional-block compact-layout gate (`lib.layout_compact`).
    A plan already within maxLayoutEnvelopeRatio/maxBlockGap is NOT moved (hash unchanged); a
    scattered plan is compacted by rigid block translations (wires/labels/flags move with their
    block); plan.wires is NO LONGER a reason to skip.  Cross-block wires / impossible layout fail
    closed (CROSS_BLOCK_WIRE / BLOCK_COMPACT_FAILED / MAX_LAYOUT_SPREAD).

    A plan-controlled meta.layoutMode value cannot bypass this gate.  Only the trusted executor
    config's explicit autoPlace=False compatibility switch remains; an already-compact manual plan
    needs no movement and keeps its hash through the normal quality check.
    Returns (effective_plan_or_None, layout-quality report or None).
    """
    cfg = cfg or {}
    if not cfg.get('autoPlace', True):
        return plan, None
    if not plan.get('blocks'):
        # legacy block-less plans: keep the old deterministic shelf fallback
        from lib import autoplace as _autoplace
        return _autoplace.autoplace(
            plan, gap=float(cfg.get('autoPlaceGap', 30.0)),
            margin=float(cfg.get('autoPlaceMargin', 12.0)),
            max_row_width=float(cfg.get('autoPlaceMaxRowWidth', 900.0)))
    from lib import layout_compact
    return layout_compact.prepare(plan, cfg)


# ----------------------------------------------------------------------------- stage list
def build_stages(plan, limits=None):
    """Deterministic stage list.

    v3.5 (ncBeforeRoute, default True): place batches -> NC chunks -> [atomic tasks + ONE block DRC]
    per route block -> attr chunks -> final read/gate.

    WHY: an NC pin that belongs to an EARLY route block stays unmarked until the NC phase, so the
    block-completion DRC reports CHECKFLOATPIN for a completed block (DRC_IN_COMPLETED_BLOCK).
    Applying the NC markers right after placement (before any block DRC) fixes that without making
    the block non-route and without skipping netlist/DRC.  Set ncBeforeRoute=false to reproduce the
    old order (place -> atoms+block DRC -> NC -> attr -> final).
    """
    lim = dict(DEFAULT_LIMITS)
    lim.update(limits or {})
    limNC = max(1, int(lim.get('ncPins', 16)))
    limAT = max(1, int(lim.get('attrParts', 8)))
    stages = []
    for b in plan['batches']['place']:
        stages.append({'id': '02_place_' + b['name'], 'kind': 'place', 'payload': b})
    nc = plan.get('nc', [])
    nc_early = bool(lim.get('ncBeforeRoute', True))
    if nc_early:
        for c in range(0, len(nc), limNC):
            stages.append({'id': '04_nc_%02d' % (c // limNC), 'kind': 'nc', 'payload': nc[c:c + limNC]})
    # ---- v3.21: ATTRIBUTE NORMALISATION FIRST (before the first block DRC).
    #      Feedback: attr value normalisation used to run AFTER block DRC -> long library values
    #      (e.g. "贴片电阻_0603_100K_±1%_1/10W") only became "100k" later, so LBL-ATTR / ATTR-PIN
    #      collisions were reported by the block DRC and the operator had to move parts afterwards.
    refs = [p['ref'] for p in plan['parts']]
    attr_before = bool(lim.get('attrBeforeBlockDrc', True))
    if attr_before:
        for c in range(0, len(refs), limAT):
            stages.append({'id': '04_attr_%02d' % (c // limAT), 'kind': 'attr', 'payload': refs[c:c + limAT]})
    check_mode = str(lim.get('checkMode') or 'final')
    for rb in plan['batches']['route']:
        for a in atomic.build_block_atoms(plan, rb, cap=int(lim.get('atomItems', 8)), block_atoms=bool(lim.get('blockAtoms', False))):
            stages.append({'id': a['stageId'], 'kind': 'atom', 'payload': a})
        if check_mode != 'final':
            stages.append({'id': '03_blockdrc_' + rb['name'], 'kind': 'block_drc',
                           'payload': {'block': rb['name'], 'keys': atomic.block_pins(plan, rb)}})
    if not nc_early:
        for c in range(0, len(nc), limNC):
            stages.append({'id': '04_nc_%02d' % (c // limNC), 'kind': 'nc', 'payload': nc[c:c + limNC]})
    if not attr_before:
        for c in range(0, len(refs), limAT):
            stages.append({'id': '04_attr_%02d' % (c // limAT), 'kind': 'attr', 'payload': refs[c:c + limAT]})
    stages.append({'id': '05_final_read', 'kind': 'final', 'payload': None})
    return stages


def place_geometry_problems(plan, parts_rb):
    """Overlap / out-of-bounds / duplicate checks on the readback parts (place batches: no DRC)."""
    probs = []
    seen = {}
    for p in parts_rb or []:
        ref = p.get('ref')
        if ref in seen:
            probs.append({'code': 'PART_DUPLICATE', 'message': 'part %s appears twice in readback' % ref})
        seen[ref] = p
    refs = list(seen)
    bodies = plan.get('bodies', {})

    def rect(r):
        b = bodies.get(r)
        if not b:
            return None
        p = seen.get(r)
        # bodies are in absolute coords; if the readback position differs from plan we already fail coordMismatch
        return b

    for i in range(len(refs)):
        for j in range(i + 1, len(refs)):
            a = rect(refs[i]); b = rect(refs[j])
            if not a or not b:
                continue
            x0 = max(a[0], b[0]); y0 = max(a[1], b[1]); x1 = min(a[2], b[2]); y1 = min(a[3], b[3])
            if x1 - x0 > 0.5 and y1 - y0 > 0.5:
                probs.append({'code': 'BODY_OVERLAP', 'message': '%s and %s bodies overlap (%.1f x %.1f)' % (refs[i], refs[j], x1 - x0, y1 - y0)})
    pb = plan.get('pageBounds')
    ko = plan.get('keepouts') if isinstance(plan.get('keepouts'), list) else []
    if isinstance(pb, list) and len(pb) == 4:
        for r in refs:
            b = rect(r)
            if b and (b[0] < pb[0] or b[1] < pb[1] or b[2] > pb[2] or b[3] > pb[3]):
                probs.append({'code': 'OUT_OF_BOUNDS', 'message': '%s body %s outside pageBounds %s' % (r, b, pb)})
            if b:
                for k in ko:
                    kr = k.get('rect') if isinstance(k, dict) else None
                    if not (isinstance(kr, list) and len(kr) == 4):
                        continue
                    if min(b[2], kr[2]) - max(b[0], kr[0]) > 0.01 and min(b[3], kr[3]) - max(b[1], kr[1]) > 0.01:
                        probs.append({'code': 'BODY_KEEPOUT', 'message': '%s body %s overlaps keepout %s %s' % (r, b, k.get('id'), kr)})
    return probs


class BoardRun:
    def __init__(self, eda, board, cfg, outroot, plan=None, plan_path=None, fresh=False,
                 allow_clear=False, timeout_override=None, only_final=False):
        self.eda = eda
        self.board = board
        self.cfg = cfg
        self.outroot = outroot
        self.fresh = fresh
        self.allow_clear = allow_clear
        self.only_final = only_final
        self.plan_path = plan_path
        self.bdir = os.path.join(outroot, board)
        self.shots = os.path.join(self.bdir, 'shots')
        self.stages_dir = os.path.join(self.bdir, 'stages')
        for d in (self.bdir, self.shots, self.stages_dir):
            os.makedirs(d, exist_ok=True)
        if plan is None:
            plan = load_json(os.path.join(HERE, cfg['boards'][board]['plan']))
        self.plan = plan
        self.planhash = plancheck.plan_hash(self.plan)
        self.hash_ok = (self.planhash == self.plan.get('meta', {}).get('planHash'))
        self.limits = dict(DEFAULT_LIMITS)
        self.limits.update(cfg.get('batchLimits') or {})
        self.timeout = timeout_override or cfg.get('timeoutSec', 180)
        self.ckpath = os.path.join(self.bdir, 'checkpoint.json')
        self.logpath = os.path.join(self.bdir, 'run.log')
        self.ck = None
        self.last_export = None
        self.last_fp = None
        self.t_start = None
        self.is_mock = bool(getattr(eda, 'is_fake', False))
        self.counters = {
            'invokes': 0, 'writeInvokes': 0, 'readInvokes': 0,
            'fullDrcCalls': 0, 'fullDrcTriggerStages': [],
            'timeouts': 0, 'recoveries': 0, 'skippedStages': 0,
            'closeOpenCount': 0, 'stageDurations': {}, 'stageKind': {},
            'diagShots': 0, 'blockShots': 0, 'atomicRoutineShots': 0,
            'repairAttempts': 0, 'repairSucceeded': 0, 'repairBlocks': [], 'fpChangedAtCheck': 0,
            'netBackboneExtraWires': 0,
        }
        self.stage_ids = []

    # ------------------------------------------------------------------ logging
    def log(self, msg):
        line = '[%s] %s' % (now(), msg)
        print(line, flush=True)
        with open(self.logpath, 'a', encoding='utf-8') as f:
            f.write(line + '\n')

    # ------------------------------------------------------------------ checkpoint
    def _new_ck(self):
        return {'runId': 'R' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S'), 'board': self.board,
                'planHash': self.planhash, 'executorVersion': EXECUTOR_VERSION, 'createdAt': now(),
                'updatedAt': now(), 'status': 'running', 'cleared': False, 'clearedFp': None,
                'order': [], 'stages': {}, 'attempts': 0}

    def _save_ck(self):
        self.ck['updatedAt'] = now()
        save_json(self.ckpath, self.ck)

    def _record_stage(self, sid, v, dt, shotpath=None, exppath=None, extra=None, fp=None):
        rec = {'status': 'done', 'at': now(), 'elapsed': round(dt, 1), 'fp': fp if fp is not None else v.get('fp'),
               'shot': shotpath, 'export': exppath}
        if extra:
            rec.update(extra)
        self.ck['stages'][sid] = rec
        if sid not in self.ck['order']:
            self.ck['order'].append(sid)
        self._save_ck()

    # ------------------------------------------------------------------ invoke helpers
    def _invoke(self, sid, js, timeout=None, kind='read'):
        self.counters['invokes'] += 1
        if kind == 'write':
            self.counters['writeInvokes'] += 1
        else:
            self.counters['readInvokes'] += 1
        return self.eda.invoke(js, timeout=timeout or self.timeout, label=sid)

    def _read_state_only(self):
        v, dt = self._invoke('00_open', jsgen.stage_open(self.plan), timeout=min(self.timeout, 120), kind='read')
        return v

    def _execute_with_recovery(self, sid, js, timeout=None, kind='write'):
        """Run one sub-step with the bounded timeout protocol.  Returns (v, dt, timeouts).
        On REQUEST_TIMEOUT: wait -> read-only state probe -> if fp changed: re-invoke the SAME
        idempotent sub-step (already-written items are skipped); if fp unchanged twice in a row:
        EDA_TIMEOUT_NO_PROGRESS (the sub-step is never recorded as done)."""
        no_progress = 0
        attempts = 0
        timeouts = 0
        while True:
            try:
                v, dt = self._invoke(sid, js, timeout=timeout, kind=kind)
                return v, dt, timeouts
            except EdaError as e:
                if e.code != 'REQUEST_TIMEOUT' and 'timed out' not in str(e):
                    if 'PAGE_NOT_READY' in str(e):
                        raise StageFailure('PAGE_NOT_READY', str(e)[:500], sid)
                    raise StageFailure('EDA_UNAVAILABLE', str(e)[:400], sid)
                timeouts += 1
                self.counters['timeouts'] += 1
                self.counters['recoveries'] += 1
                self.log('  TIMEOUT on %s (#%d) -> wait + read-only state probe' % (sid, timeouts))
                time.sleep(4 + 4 * no_progress)
                try:
                    sv = self._read_state_only()
                except EdaError as e2:
                    raise StageFailure('EDA_UNAVAILABLE', 'state probe failed after timeout: %s' % str(e2)[:200], sid)
                fp_now = sv.get('fp')
                if fp_now == self.last_fp:
                    no_progress += 1
                    self.log('  recovery probe: fp unchanged (%s) -> no progress %d' % (fp_now, no_progress))
                else:
                    no_progress = 0
                    self.log('  recovery probe: state changed (fp=%s) -> re-invoke idempotent sub-step' % fp_now)
                    self.last_fp = fp_now
                if no_progress >= 2:
                    raise StageFailure('EDA_TIMEOUT_NO_PROGRESS', 'sub-step %s: timeout, 2 consecutive probes show no progress' % sid, sid)
                attempts += 1
                if attempts > 8:
                    raise StageFailure('EDA_TIMEOUT_NO_PROGRESS', 'sub-step %s: too many timeout attempts (%d)' % (sid, attempts), sid)

    # ------------------------------------------------------------------ run
    def run(self):
        self.t_start = time.time()
        # ---- LAYOUT PREFLIGHT (rc19, merged from v3.16.1-layoutfix): direct LLM plans must pass
        # deterministic shelf placement before the first EDA write; cannot be bypassed by skipping
        # `plan_tool autoplace`.  Trusted config opt-out: cfg.autoPlace=False; plan metadata cannot bypass it.
        _effective, _aprep = prepare_effective_plan(self.plan, self.cfg)
        if _aprep is not None:
            save_json(os.path.join(self.bdir, 'autoplace-report.json'), _aprep)
            if isinstance(_aprep, dict) and _aprep.get('schema') == 'layout-quality/1':
                save_json(os.path.join(self.bdir, 'layout-quality.json'), _aprep)
            if _effective is None:
                return self._fail(_aprep.get('errorCode', 'PAGE_CAPACITY_EXCEEDED'),
                                  _aprep.get('blockedReason', 'autoplace failed'))
            self.plan = _effective
            save_json(os.path.join(self.bdir, 'effective-plan.json'), self.plan)
            self.planhash = plancheck.plan_hash(self.plan)
            self.hash_ok = (self.planhash == self.plan.get('meta', {}).get('planHash'))
            if self.is_mock:
                self.eda.plan = self.plan        # FakeEda must read the effective (compacted) plan
        # ---- rc27.3 (Codex P1): orthogonal continuous autoroute (opt-in: cfg.autoRoute / --autoroute).
        # Runs AFTER the compact layout (so it uses final pin positions), only for wire-less plans.
        # Fail closed: ROUTE_FAILED / ROUTE_NO_PORT / ROUTE_CLEARANCE_FAILED / ROUTE_CONNECTIVITY_FAILED.
        if self.cfg.get('autoRoute') and not self.plan.get('wires'):
            from lib import autoroute as _autoroute
            _rp, _rrep = _autoroute.autoroute(self.plan, self.cfg)
            save_json(os.path.join(self.bdir, 'autoroute-report.json'), _rrep)
            if _rp is None and _rrep.get('errorCode') not in ('ROUTE_NOT_NEEDED',):
                return self._fail(_rrep.get('errorCode') or 'AUTOROUTE_FAILED',
                                  _rrep.get('blockedReason') or 'autoroute failed')
            if _rp is not None:
                self.plan = _rp
                save_json(os.path.join(self.bdir, 'effective-plan.json'), self.plan)
                self.planhash = plancheck.plan_hash(self.plan)
                self.hash_ok = (self.planhash == self.plan.get('meta', {}).get('planHash'))
                if self.is_mock:
                    self.eda.plan = self.plan
        # ---- OFFLINE HARD GATE: a plan that is invalid (incl. pageBounds / keepout / frame issues) fails
        #      HERE, before the first EDA invoke: zero writes, zero reads, no part placed.
        issues, _stats = plancheck.validate_plan(self.plan)
        if issues:
            return self._fail('PLAN_INVALID', 'plan validation failed (%d issues): %s' % (len(issues), json.dumps([(i['code'], i['path']) for i in issues[:12]], ensure_ascii=False)))
        # ---- v3.6 REAL-EDA strict frame gate: before the first invoke, the frame/title-block evidence MUST be
        #      a measurement of THIS page (REAL_PAGE_PNG_MEASUREMENT).  A TEST_FIXTURE / unmeasured frame is
        #      refused -> 0 writes.  (Mock/FakeEda runs keep using the documented fixture.)
        if not self.is_mock:
            _fi, _fs = plancheck.validate_plan(self.plan, strict_frame=True)
            if _fi:
                return self._fail('FRAME_NOT_VERIFIED', 'real-EDA pre-write gate: frame/title-block geometry is not a verified measurement of this page (%d issues): %s' % (
                    len(_fi), json.dumps([(i['code'], i['path']) for i in _fi[:10]], ensure_ascii=False)))
        if not self.hash_ok:
            return self._fail('PLAN_INVALID', 'plan meta.planHash != recomputed hash')
        if self.fresh and not self.allow_clear and self.plan.get('wireMode')!='tree-v1':
            return self._fail('CLEAR_NOT_ALLOWED', '--fresh requires --allow-clear (explicit permission to clear the page); nothing was written')
        # ---- POLICY (single fresh + at most one local repair per block): a failed fresh attempt on this
        #      out dir / page / plan may NOT be retried with another fresh / whole-page redraw.
        if self.fresh and (self.allow_clear or self.plan.get('wireMode')=='tree-v1'):
            prior = self._policy_prior()
            bad = [a for a in prior if a.get('outcome') not in ('PASS', 'PASS_WITH_BLOCKED')]
            if bad:
                return self._fail('POLICY_STOP', 'single-fresh policy: this out dir already holds a failed fresh attempt for the same page+plan (%s at %s). No second fresh, no whole-page redraw, no PASS farming: fix the plan offline and use a newly authorised blank page.' % (bad[-1].get('outcome'), bad[-1].get('at')))
        stages = build_stages(self.plan, self.limits) if not self.only_final else []
        self._stages_meta = stages
        self.stage_ids = [s['id'] for s in stages]
        ck_new = False
        ck_loaded = None if self.fresh else load_json(self.ckpath, None)
        if self.fresh or ck_loaded is None or ck_loaded.get('planHash') != self.planhash or ck_loaded.get('executorVersion') != EXECUTOR_VERSION:
            ck_new = True
            if not self.fresh and ck_loaded is None:
                return self._fail('STATE_CONFLICT', 'no checkpoint for this plan in this out dir; run with --fresh --allow-clear to start a new run (no auto clear)')
            if not self.fresh and ck_loaded is not None:
                # epoch mismatch on a non-fresh resume = unknown state -> never auto-clear; require --fresh --allow-clear
                return self._fail('STATE_CONFLICT', 'checkpoint epoch mismatch (checkpoint planHash=%s executorVersion=%s vs plan %s / %s); refusing to clear without --fresh --allow-clear' % (
                    str(ck_loaded.get('planHash'))[:16], ck_loaded.get('executorVersion'), self.planhash[:16], EXECUTOR_VERSION))
            self.ck = self._new_ck()
            self.ck['canvasTrees'] = bool(self.cfg.get('canvasTrees'))
        else:
            self.ck = ck_loaded
            self.cfg['canvasTrees'] = bool(self.ck.get('canvasTrees',False))
            self.ck['attempts'] = int(self.ck.get('attempts', 0)) + 1
        self.ck['executorVersion'] = EXECUTOR_VERSION
        self.ck['planHash'] = self.planhash
        self.ck['status'] = 'running'
        if self.fresh:
            import shutil
            for d in (self.shots, self.stages_dir):
                if os.path.isdir(d):
                    shutil.rmtree(d)
                os.makedirs(d, exist_ok=True)
            for f in ('final_readback.json', 'gate.json', 'perf.json', 'error.json'):
                try:
                    os.remove(os.path.join(self.bdir, f))
                except OSError:
                    pass
        self._save_ck()
        self.log('=== board %s  planHash=%s  executor=%s  attempt=%d  fresh=%s  allowClear=%s  evidence=%s ===' % (
            self.board, self.planhash[:16], EXECUTOR_VERSION, self.ck['attempts'], self.fresh, self.allow_clear,
            'mock/fake-eda' if self.is_mock else 'real-eda'))

        # ---- 00_open (read-only) + page safety
        try:
            v0, dt0 = self._invoke('00_open', jsgen.stage_open(self.plan), timeout=min(self.timeout, 120), kind='read')
        except EdaError as e:
            return self._fail('EDA_UNAVAILABLE', '00_open failed: %s' % str(e)[:300])
        if v0.get('ok') is False and v0.get('code') == 'PAGE_NOT_READY':
            _pc = v0.get('precheck') or {}
            save_json(os.path.join(self.bdir, 'page_precheck.json'), _pc)
            self.ck['pagePrecheck'] = _pc
            _b = _pc.get('before') or {}; _a = _pc.get('after') or {}
            _msg = ('PAGE_NOT_READY: actual project=%s / page=%s / readyState=%s (expected project=%s / page=%s); '
                    'reopenAttempts=%s waitedMs=%s elapsedMs=%s; action: %s' % (
                        _a.get('projectUuid'), _a.get('pageUuid'), _a.get('readyState') or _b.get('readyState'), _pc.get('expected', {}).get('projectUuid'),
                        _pc.get('expected', {}).get('pageUuid'), _pc.get('reopenAttempts'), _pc.get('waitedMs'), _pc.get('elapsedMs'), _pc.get('action')))
            self.log('  00_open: ' + _msg)
            self._save_ck()
            return self._fail('PAGE_NOT_READY', _msg)
        if v0.get('precheck'):
            save_json(os.path.join(self.bdir, 'page_precheck.json'), v0['precheck'])
            self.ck['pagePrecheck'] = v0['precheck']
        fp0 = v0.get('fp')
        idn = v0.get('identity') or {}
        self.log('  00_open: fp=%s counts=%s identity=%s' % (fp0, v0.get('counts'), json.dumps(idn, ensure_ascii=False)[:200]))
        self.ck['open'] = {'at': now(), 'fp': fp0, 'counts': v0.get('counts'), 'identity': idn}
        # page safety: the actually-open project/page must be exactly the plan's (before ANY write)
        exp_proj = str(self.plan.get('projectUuid', ''))
        exp_page = str(self.plan.get('pageUuid', ''))
        got_proj = str(idn.get('projectUuid') or '')
        got_page = str(idn.get('pageUuid') or '')
        if not got_proj or not got_page:
            self._save_ck()
            return self._fail('STATE_CONFLICT', 'page identity unreadable (project=%r page=%r); refusing to write/clear. err=%s' % (got_proj, got_page, str(idn.get('err'))[:200]))
        if got_proj != exp_proj or got_page != exp_page:
            self._save_ck()
            return self._fail('STATE_CONFLICT', 'page identity mismatch: open project/page=%s/%s but plan says %s/%s; refusing to write/clear' % (got_proj[:12], got_page[:12], exp_proj[:12], exp_page[:12]))

        # ---- BOARD/PCB association precheck (read-only, folded into the same 00_open response:
        #      NO extra EDA invoke, NO write).  A schematic-only page used to be drawn all the way
        #      through placement and only then fail as final lint_zero=None.
        _bc = v0.get('boardCheck') if isinstance(v0, dict) else None
        if isinstance(_bc, dict):
            save_json(os.path.join(self.bdir, 'board_precheck.json'), _bc)
            self.ck['boardPrecheck'] = {k: _bc.get(k) for k in ('ok', 'code', 'reason', 'boardCount', 'boardPcbCount',
                                                               'standalonePcbCount', 'matchedBoard', 'action')}
            self._save_ck()
            if not _bc.get('ok'):
                _detail = json.dumps({k: _bc.get(k) for k in ('code', 'reason', 'boardCount', 'boardPcbCount', 'matchedBoard')},
                                     ensure_ascii=False, default=str)
                self.log('  00_open board precheck: ' + _detail)
                if _bc.get('code') == 'BOARD_PRECHECK_UNAVAILABLE':
                    return self._fail('BOARD_PRECHECK_UNAVAILABLE',
                                      'Board 预检只读调用失败，未写入任何器件；无法确认原理图与 PCB 的 Board 关联: ' + _detail)
                return self._fail('BOARD_REQUIRED', BOARD_REQUIRED_MESSAGE + ' ' + _detail, stage='00_board_precheck')
        else:
            return self._fail('BOARD_PRECHECK_UNAVAILABLE',
                              'Board 预检结果缺失（00_open 未返回 boardCheck），未写入任何器件；停止以免在无 Board 时继续。')

        if self.plan.get('wireMode')=='tree-v1' and not self.ck.get('cleared') and not self.only_final:
            cnt=v0.get('counts') or {}
            if any(cnt.get(k)!=0 for k in ('parts','wires','flags')):
                return self._fail('PAGE_NOT_EMPTY','Clean mode requires a blank target, no deletion performed.')
        if not self.fresh and not ck_new:
            if not self.ck.get('cleared'):
                self.log('  reconcile: clear phase in progress (cleared=false); actual fp=%s -> continue clear from current state' % fp0)
            else:
                order = self.ck.get('order', [])
                stages_ck = self.ck.get('stages', {})
                k = -1
                for i in range(len(order) - 1, -1, -1):
                    if stages_ck.get(order[i], {}).get('fp') == fp0:
                        k = i
                        break
                if k < 0 and (self.ck.get('partial') or {}).get('fp') == fp0 and (self.ck.get('partial') or {}).get('stage') in self.stage_ids:
                    psid = self.ck['partial']['stage']
                    pos = self.stage_ids.index(psid)
                    keep = [x for x in order if (x not in self.stage_ids) or (self.stage_ids.index(x) < pos)]
                    for sid2 in list(stages_ck):
                        if sid2 in self.stage_ids and self.stage_ids.index(sid2) >= pos:
                            stages_ck.pop(sid2, None)
                    self.ck['order'] = keep
                    self.ck['cleared'] = '01_clear_finalize' in keep
                    self.ck['assumedDone'] = sorted(set(self.ck.get('assumedDone', [])) | set(self.stage_ids[:pos]))
                    self.ck.pop('partial', None)
                    self.log('  reconcile: actual state (fp=%s) equals the partial result of failed stage %s -> resume from that stage' % (fp0, psid))
                    self._save_ck()
                    k = len(keep) - 1
                elif k < 0 and (self.ck.get('inFlight') or {}).get('stage') in self.stage_ids:
                    isid = self.ck['inFlight']['stage']
                    pos2 = self.stage_ids.index(isid)
                    keep2 = [x for x in order if (x not in self.stage_ids) or (self.stage_ids.index(x) < pos2)]
                    for sid3 in list(stages_ck):
                        if sid3 in self.stage_ids and self.stage_ids.index(sid3) >= pos2:
                            stages_ck.pop(sid3, None)
                    self.ck['order'] = keep2
                    self.ck['cleared'] = '01_clear_finalize' in keep2
                    self.ck['assumedDone'] = sorted(set(self.ck.get('assumedDone', [])) | set(self.stage_ids[:pos2]))
                    self.ck.pop('inFlight', None)
                    self.log('  reconcile: checkpoint says stage %s was in flight when interrupted; actual fp=%s -> re-run that idempotent stage' % (isid, fp0))
                    self._save_ck()
                    k = len(keep2) - 1
                if k < 0:
                    self._save_ck()
                    exp = stages_ck.get(order[-1], {}).get('fp') if order else None
                    return self._fail('STATE_CONFLICT', 'actual state fp=%s matches no checkpoint stage (last recorded fp=%s); stopping without writing' % (fp0, exp))
                if k + 1 < len(order):
                    self.log('  reconcile: actual state matches stage #%d (%s); truncating %d later checkpoint stages (will re-run): %s' % (
                        k, order[k], len(order) - k - 1, ','.join(order[k + 1:][:8])))
                    for sid in order[k + 1:]:
                        stages_ck.pop(sid, None)
                    self.ck['order'] = order[:k + 1]
                    self.ck['cleared'] = '01_clear_finalize' in self.ck['order']
                    self._save_ck()
                else:
                    self.log('  reconcile: actual state matches the last completed stage (%s) -> resume from first unfinished stage' % order[k])
        self.last_fp = fp0
        self.ck['lastFp'] = fp0
        self._save_ck()

        if self.only_final:
            try:
                return self._final_read_and_gate()
            except StageFailure as e:
                return self._fail(e.code, e.message, e.stage)

        # ---- clear phase (only when checkpoint says not cleared; only reachable with --fresh --allow-clear or resumed cleared=false)
        try:
            if not self.ck.get('cleared'):
                empty = False
                for rnd in range(80):
                    sid = '01_clear_%02d' % rnd
                    v, dt, tmo = self._execute_with_recovery(sid, jsgen.stage_clear_batch(self.plan, self.limits.get('clearWires', 64), self.limits.get('clearParts', 64)), timeout=self.timeout, kind='write')
                    self.counters['stageDurations'][sid] = round(dt, 1)
                    self.counters['stageKind'][sid] = 'clear'
                    self.log('  clear batch %02d: delW=%s delP=%s left wires=%s parts=%s (%.1fs)' % (rnd, v.get('delW'), v.get('delP'), v.get('wiresLeft'), v.get('partsLeft'), dt))
                    self.ck['stages'][sid] = {'status': 'done', 'at': now(), 'elapsed': round(dt, 1), 'fp': None}
                    if sid not in self.ck['order']:
                        self.ck['order'].append(sid)
                    self._save_ck()
                    if v.get('wiresLeft', 1) == 0 and v.get('partsLeft', 1) == 0:
                        empty = True
                        break
                if not empty:
                    return self._fail('EXECUTION_FAIL', 'clear phase did not reach empty page')
                v, dt, tmo = self._execute_with_recovery('01_clear_finalize', jsgen.stage_clear_finalize(self.plan), timeout=self.timeout, kind='write')
                self.counters['closeOpenCount'] += 1
                self.counters['stageDurations']['01_clear_finalize'] = round(dt, 1)
                self.counters['stageKind']['01_clear_finalize'] = 'clear'
                if not v.get('cleared'):
                    return self._fail('STATE_CONFLICT', 'page not empty after clear: %s' % json.dumps({k: v.get(k) for k in ('parts', 'flags', 'wires')}))
                self.ck['cleared'] = True
                self.ck['clearedFp'] = v.get('fp')
                self._record_stage('01_clear_finalize', v, dt)
                self.last_fp = v.get('fp')
                self.log('  cleared: %s' % json.dumps({k: v.get(k) for k in ('parts', 'flags', 'wires', 'fp')}))
            else:
                self.log('  clear skipped (checkpoint: already cleared for this plan/executor epoch)')
        except StageFailure as e:
            return self._fail(e.code, e.message, e.stage)

        # ---- stage loop
        try:
            for st in stages:
                sid = st['id']
                if sid in set(self.ck.get('assumedDone', [])):
                    self.counters['skippedStages'] += 1
                    self.log('SKIP  %-34s assumed done (state was ahead of checkpoint after interrupted in-flight stage)' % sid)
                    continue
                rec = self.ck['stages'].get(sid)
                if rec and rec.get('status') == 'done' and rec.get('fp') is not None:
                    self.counters['skippedStages'] += 1
                    self.log('SKIP  %-34s checkpoint hit (fp=%s) -> 0 EDA invoke' % (sid, rec.get('fp')))
                    self.last_fp = rec.get('fp')
                    continue
                self.ck['inFlight'] = {'stage': sid, 'at': now()}
                self._save_ck()
                t0 = time.time()
                v, dt = self._execute_stage(st)
                self.counters['stageDurations'][sid] = round(dt, 1)
                self.counters['stageKind'][sid] = st['kind']
                self.ck.pop('inFlight', None)
                self.last_fp = v.get('fp', self.last_fp)
        except StageFailure as e:
            return self._fail(e.code, e.message, e.stage)

        return self._final_gate()

    # ------------------------------------------------------------------ stage dispatch
    def _execute_stage(self, st):
        sid, kind, payload = st['id'], st['kind'], st['payload']
        if kind == 'place':
            js = jsgen.stage_place(self.plan, payload)
            v, dt, tmo = self._execute_with_recovery(sid, js, kind='write')
            bad = v.get('fails') or v.get('pinMismatch') or v.get('coordMismatch')
            if bad:
                raise StageFailure('PLAN_INVALID', json.dumps({k: v.get(k) for k in ('fails', 'pinMismatch', 'coordMismatch')}, ensure_ascii=False)[:500], sid)
            gp = place_geometry_problems(self.plan, v.get('parts'))
            if gp:
                raise StageFailure('PLACE_GEOMETRY_FAIL', json.dumps(gp, ensure_ascii=False)[:500], sid)
            shotpath, exppath = self._save_png(sid, v)
            self._record_stage(sid, v, dt, shotpath, exppath, extra={'kind': 'place', 'added': v.get('added'), 'skipped': v.get('skipped'), 'counts': v.get('counts')})
            self.log('  place %-14s added=%d skipped=%d partsNow=%d geom=ok (no DRC) fp=%s (%.1fs)' % (
                payload['name'], len(v.get('added', [])), len(v.get('skipped', [])), v.get('partsNow', 0), v.get('fp'), dt))
            return v, dt
        if kind == 'atom':
            return self._execute_atom(sid, payload)
        if kind == 'block_drc':
            return self._execute_block_drc(sid, payload)
        if kind == 'nc':
            js = jsgen.stage_nc(self.plan, payload)
            v, dt, tmo = self._execute_with_recovery(sid, js, kind='write')
            if v.get('fails') or v.get('bad'):
                raise StageFailure('EXECUTION_FAIL', 'nc %s fails=%s bad=%s' % (sid, str(v.get('fails'))[:200], str(v.get('bad'))[:200]), sid)
            self._record_stage(sid, v, dt, extra={'kind': 'nc', 'done': v.get('done'), 'skipped': v.get('skipped'), 'ncCount': v.get('ncCount')})
            self.log('  nc  %-24s done=%d skipped=%d ncOk=%d fp=%s (%.1fs)' % (sid, v.get('done', 0), v.get('skipped', 0), v.get('ncCount', 0), v.get('fp'), dt))
            return v, dt
        if kind == 'attr':
            js = jsgen.stage_attr(self.plan, payload)
            v, dt, tmo = self._execute_with_recovery(sid, js, kind='write')
            if v.get('problems') or v.get('violations'):
                raise StageFailure('EXECUTION_FAIL', 'attr %s problems=%s violations=%s' % (sid, str(v.get('problems'))[:200], str(v.get('violations'))[:200]), sid)
            self._record_stage(sid, v, dt, extra={'kind': 'attr', 'changed': v.get('changed'), 'skipped': v.get('skipped'), 'noValue': v.get('noValue')})
            if v.get('timing'): self.log('  attr-timing %-16s %s' % (sid, json.dumps(v.get('timing'), ensure_ascii=False)))
            self.log('  attr %-23s changed=%d skipped=%d noValue=%s fp=%s (%.1fs)' % (sid, v.get('changed', 0), v.get('skipped', 0), v.get('noValue'), v.get('fp'), dt))
            return v, dt
        if kind == 'final':
            v, dt, tmo = self._execute_with_recovery(sid, jsgen.stage_final_read(self.plan), timeout=max(self.timeout, 120), kind='read')
            self.counters['fullDrcCalls'] += 1
            self.counters['fullDrcTriggerStages'].append(sid)
            self.counters['closeOpenCount'] += 1
            shotpath, exppath = self._save_png(sid, v)
            if exppath:
                self.last_export = exppath
            self._record_stage(sid, v, dt, shotpath, exppath, extra={'kind': 'final'})
            save_json(os.path.join(self.bdir, 'final_readback.json'), v)
            self.ck['finalExport'] = exppath
            self._save_ck()
            self.log('  final: parts=%d flags=%d wires=%d segs=%d labels=%d DRC=%s lint=%s texts=%s fp=%s (%.1fs)' % (
                len(v.get('parts', [])), len(v.get('flags', [])), len(v.get('wires', [])), v.get('segs', 0), len(v.get('labels', [])),
                (v.get('drc') or {}).get('total'), (v.get('lint') or {}).get('total'), len(v.get('texts') or []), v.get('fp'), dt))
            return v, dt
        raise StageFailure('EXECUTION_FAIL', 'unknown stage kind %s' % kind, sid)

    # ------------------------------------------------------------------ atomic task
    def _execute_atom(self, sid, atom):
        """Execute one atomic task (v3.2).

        * per side (2-pin device: side1 -> side2) write items in <=atomItems chunks (idempotent);
        * ONE fresh local readback/check after all sides (no routine screenshot, no full DRC);
        * policy: at most `maxRepairsPerBlock` (default 1) LOCAL repair for this block — re-invoke the
          idempotent writes of the failed atom (already-written items are skipped) then re-check ONCE;
          if it still fails: diagnostic screenshot + ONE diagnostic full DRC + stop (no page redraw).
        If side 1 fails to write, side 2 is NOT attempted.
        """
        block = atom['block']
        lim = max(1, int(self.limits.get('atomItems', 8)))
        sides = atom.get('sides', [])
        total_dt = 0.0
        side_log = []
        max_repairs = max(0, int(self.limits.get('maxRepairsPerBlock', 1)))
        atom_key = {'key': atom['key'], 'label': atom['label'], 'kind': atom['kind']}

        def last_written_fp():
            for rec in reversed(side_log):
                if rec.get('fp'):
                    return rec['fp']
            return ''

        def write_side(si, side, sub_prefix):
            nonlocal total_dt
            items = list(side['items'])
            # ---- v3.4 net-dependency fix (M3F/HY4F feedback: R2 named-wire atom ran early while its
            #      same-net unnamed continuation fragments belonged to later atoms -> local check failed).
            #      If this side writes a NAMED wire, complete the WHOLE same-net wire component here
            #      ("整条命名网络先建完").  The later owning atoms simply skip those wires (coveredBy).
            if self.limits.get('netBackbone', True):
                _wids = [it['i'] for it in items if it['t'] == 'w']
                _named = [i for i in _wids if (self.plan.get('wires') or [{}] * (i + 1))[i].get('net')]
                if _named:
                    if getattr(self, '_wire_comp', None) is None:
                        self._wire_comp = atomic.net_component_wires(self.plan)
                    _have = set(_wids)
                    _extra = []
                    for i in _named:
                        for j in (self._wire_comp.get(i) or [i]):
                            if j not in _have:
                                _have.add(j); _extra.append({'t': 'w', 'i': j})
                    if _extra:
                        self.counters['netBackboneExtraWires'] = int(self.counters.get('netBackboneExtraWires', 0)) + len(_extra)
                        items = items + sorted(_extra, key=lambda x: x['i'])
                        self.log('    atom-write %-34s side%d: net-backbone completion +%d wire(s) %s (named %s)' % (
                            sid, si, len(_extra), ','.join('w%d' % x['i'] for x in _extra), ','.join('w%d' % i for i in _named)))
            chunks = [items[c:c + lim] for c in range(0, len(items), lim)] or [[]]
            for ci, chunk in enumerate(chunks):
                if not chunk:
                    continue
                sub = '%s/%ss%d' % (sid, sub_prefix, si) if sub_prefix else '%s/s%d' % (sid, si)
                js = jsgen.stage_atom_write(self.plan, block, chunk,
                        canvas_trees=self.cfg.get('canvasTrees',False))
                v, dt, tmo = self._execute_with_recovery(sub, js, kind='write')
                total_dt += dt
                if v.get('fails'):
                    # side write failed -> do NOT continue to the next side; locate the exact item (label -> ref.pin)
                    loc = []
                    for fj in (v.get('fails') or []):
                        itj = str((fj or {}).get('item') or '')
                        lab = None
                        if itj.startswith('l') and itj[1:].isdigit():
                            try:
                                lb = self.plan['labels'][int(itj[1:])]
                                lab = '%s.%s' % (lb.get('ref'), lb.get('pin'))
                            except Exception:
                                lab = None
                        loc.append({'item': itj, 'refPin': lab})
                    self.ck['partial'] = {'stage': sid, 'fp': v.get('fp'), 'at': now()}
                    self._save_ck()
                    raise StageFailure('ATOM_SIDE_FAILED', 'atomic task %s side %d write failed: %s LOCATE=%s' % (sid, si, json.dumps(v.get('fails'), ensure_ascii=False)[:300], json.dumps(loc, ensure_ascii=False)[:200]), sid)
                side_log.append({'side': si, 'chunk': ci, 'phase': sub_prefix or 'w', 'created': v.get('created', []), 'skipped': v.get('skipped', []), 'elapsed': round(dt, 1), 'fp': v.get('fp')})
                if v.get('fp'):
                    self.last_fp = v['fp']
                self.log('    atom-write %-34s side%d chunk%d created=%s skipped=%s fp=%s (%.1fs)' % (
                    sid, si, ci, ','.join(v.get('created', [])) or '-', ','.join(v.get('skipped', [])) or '-', v.get('fp'), dt))

        def run_check(label):
            nonlocal total_dt
            pins = localcheck.atom_pins(self.plan, atom)
            js = jsgen.stage_atom_check(self.plan, pins, block, atom_key, expect_fp=last_written_fp())
            v, dt, tmo = self._execute_with_recovery(label, js, timeout=max(self.timeout, 120), kind='read')
            total_dt += dt
            return v, pins

        def diag_and_raise(problems, v, repaired):
            """ONE diagnostic screenshot + ONE diagnostic full DRC, then stop the run for this page."""
            shotpath = None
            try:
                sj = jsgen.stage_diag_shot(self.plan)
                sv, sdt, _ = self._execute_with_recovery(sid + '/shot', sj, timeout=max(self.timeout, 120), kind='read')
                shotpath, _ = self._save_png(sid + '__diag', sv)
                self.counters['diagShots'] += 1
                self.counters['stageDurations'][sid + '/shot'] = round(sdt, 1)
            except StageFailure as e:
                self.log('  diag screenshot failed: %s' % str(e.message)[:160])
            diag = None
            try:
                pins_d = localcheck.atom_pins(self.plan, atom)
                dj = jsgen.stage_block_drc(self.plan, block, pins_d)
                dv, ddt, _ = self._execute_with_recovery(sid + '/diag', dj, timeout=max(self.timeout, 120), kind='read')
                self.counters['fullDrcCalls'] += 1
                self.counters['fullDrcTriggerStages'].append('diag:' + sid)
                diag = {'trigger': 'local-check failed%s: ' % (' after local repair' if repaired else '') + ','.join(sorted(set(p['code'] for p in problems))),
                        'drc': dv.get('drc'), 'lint': dv.get('lint')}
            except StageFailure as e:
                diag = {'trigger': 'local-check failed; diagnostic DRC also failed: ' + str(e.message)[:120]}
            self.ck['partial'] = {'stage': sid, 'fp': v.get('fp'), 'at': now()}
            self._save_ck()
            save_json(os.path.join(self.bdir, 'diagnostic_%s.json' % sid), {'atom': atom, 'problems': problems, 'diagnostic': diag,
                                                                            'repairedOnce': bool(repaired), 'shot': shotpath})
            raise StageFailure('ATOM_CHECK_FAILED', 'atomic task %s local check failed%s: %s' % (
                sid, ' after 1 local repair' if repaired else '', json.dumps(problems, ensure_ascii=False)[:500]), sid)

        def fp_changed(v):
            if v.get('expectedFp') and v.get('fpChanged'):
                self.counters['fpChangedAtCheck'] = int(self.counters.get('fpChangedAtCheck', 0)) + 1
                self.log('    atom-check %-26s FRESH READBACK fp differs from write fp (%s -> %s): using the fresh snapshot; local check re-validates it' % (
                    sid, str(v.get('expectedFp'))[:28], str(v.get('fp'))[:28]))
                return True
            return False

        # ---- round 0: normal write + check
        for si, side in enumerate(sides):
            write_side(si, side, '')
        if str(self.limits.get('checkMode') or 'final') != 'atom':
            # v3.22: NO per-atom local check (user request: write everything, check at the end).
            # The final readback + full DRC/lint/netlist gate is the check.
            v = {'fp': last_written_fp()}
            rec_extra = {'kind': 'atom', 'atomKey': atom['key'], 'atomLabel': atom['label'], 'atomKind': atom['kind'],
                         'sides': len(sides), 'writes': side_log,
                         'checks': {'netlist': 'SKIPPED', 'connectivity': 'SKIPPED', 'geometry': 'SKIPPED'},
                         'checkMode': str(self.limits.get('checkMode') or 'final'),
                         'routineShot': False, 'repairedOnce': False, 'fpChangedAtCheck': False}
            self._record_stage(sid, v, total_dt, None, None, extra=rec_extra)
            self.log('  atom %-26s [%s] sides=%d -> write only (checkMode=%s: no atom check; final DRC/netlist gate verifies) fp=%s (%.1fs)' % (
                atom['label'], atom['kind'], len(sides), str(self.limits.get('checkMode') or 'final'), v.get('fp'), total_dt))
            return v, total_dt
        v, pins = run_check(sid + '/chk')
        problems = localcheck.local_check(self.plan, atom, v)
        changed0 = fp_changed(v)
        repaired = False
        if problems and max_repairs >= 1:
            # ---- policy: ONE local repair for this block (re-invoke idempotent writes + one re-check)
            repaired = True
            self.counters['repairAttempts'] += 1
            self.counters['repairBlocks'].append(block)
            self.log('  LOCAL REPAIR #1 for block %s (atom %s): re-invoke idempotent writes, then re-check once' % (block, sid))
            for si, side in enumerate(sides):
                write_side(si, side, 'r0/')
            v, pins = run_check(sid + '/r0/chk')
            problems = localcheck.local_check(self.plan, atom, v)
            changed0 = fp_changed(v) or changed0
            if not problems:
                self.counters['repairSucceeded'] += 1
                self.log('  LOCAL REPAIR #1 for block %s succeeded (atom %s)' % (block, sid))
        if problems:
            diag_and_raise(problems, v, repaired)
        rec_extra = {'kind': 'atom', 'atomKey': atom['key'], 'atomLabel': atom['label'], 'atomKind': atom['kind'],
                     'sides': len(sides), 'writes': side_log, 'checks': {'netlist': 'ok', 'connectivity': 'ok', 'geometry': 'ok'},
                     'routineShot': False, 'repairedOnce': repaired, 'fpChangedAtCheck': bool(changed0)}
        self._record_stage(sid, v, total_dt, None, None, extra=rec_extra)
        self.log('  atom %-26s [%s] sides=%d -> local checks ok (netlist/sim/geom; no DRC; no routine shot) fp=%s (%.1fs)' % (
            atom['label'], atom['kind'], len(sides), v.get('fp'), total_dt))
        return v, total_dt

    # ------------------------------------------------------------------ block completion DRC
    def _execute_block_drc(self, sid, payload):
        block = payload['block']
        keys = payload['keys']
        js = jsgen.stage_block_drc(self.plan, block, keys)
        v, dt, tmo = self._execute_with_recovery(sid, js, timeout=max(self.timeout, 120), kind='read')
        self.counters['fullDrcCalls'] += 1
        self.counters['fullDrcTriggerStages'].append(sid)
        nc = v.get('netcheck') or {}
        if nc.get('mismatch'):
            raise StageFailure('NETLIST_DIFF', 'block %s netlist mismatch: %s' % (block, str(nc.get('mismatch'))[:300]), sid)
        done_blocks = set()
        for k2, rec in self.ck.get('stages', {}).items():
            if k2.startswith('03_blockdrc_') and rec.get('status') == 'done':
                done_blocks.add(k2[len('03_blockdrc_'):])
        done_blocks.add(block)
        _attrs_done_now = any(str(_o).startswith('04_attr') for _o in (self.ck.get('order') or []))
        problems, allowed = localcheck.classify_intermediate(self.plan, v.get('drc'), v.get('lint'), done_blocks, attrs_done=_attrs_done_now)
        if problems:
            raise StageFailure('DRC_LINT_FAIL', 'block %s: %s' % (block, json.dumps(problems, ensure_ascii=False)[:600]), sid)
        shotpath, _ = self._save_png(sid, v)
        self.counters['blockShots'] = int(self.counters.get('blockShots', 0)) + 1
        self._record_stage(sid, v, dt, shotpath, None, extra={'kind': 'block_drc', 'block': block, 'checked': nc.get('checked'),
                                                           'drcTotal': (v.get('drc') or {}).get('total'), 'lintTotal': (v.get('lint') or {}).get('total'),
                                                           'allowedIntermediate': allowed})
        self.log('  block-drc %-14s pins=%s mismatch=0 DRC=%s lint=%s allowedIntermediate=%s fp=%s (%.1fs)' % (
            block, nc.get('checked'), (v.get('drc') or {}).get('total'), (v.get('lint') or {}).get('total'), json.dumps(allowed, ensure_ascii=False), v.get('fp'), dt))
        return v, dt

    # ------------------------------------------------------------------ png / gate
    def _save_png(self, sid, v):
        shotpath = None
        png = v.pop('png', None) if isinstance(v, dict) else None
        if isinstance(png, dict) and png.get('b64') and sid != '00_open':
            shotpath = os.path.join(self.shots, sid + '.png')
            with open(shotpath, 'wb') as f:
                f.write(base64.b64decode(png['b64']))
        exp = v.pop('pngExport', None) if isinstance(v, dict) else None
        exppath = None
        if isinstance(exp, dict) and exp.get('b64'):
            exppath = os.path.join(self.shots, '05_final_export.png' if sid == '05_final_read' else sid + '_export.png')
            with open(exppath, 'wb') as f:
                f.write(base64.b64decode(exp['b64']))
        if sid == '05_final_read':
            self.last_export = exppath
        return shotpath, exppath

    def _final_read_and_gate(self):
        v, dt, tmo = self._execute_with_recovery('05_final_read', jsgen.stage_final_read(self.plan), timeout=max(self.timeout, 120), kind='read')
        self.counters['fullDrcCalls'] += 1
        self.counters['fullDrcTriggerStages'].append('05_final_read')
        self.counters['closeOpenCount'] += 1
        self.counters['stageDurations']['05_final_read'] = round(dt, 1)
        self.counters['stageKind']['05_final_read'] = 'final'
        shotpath, exppath = self._save_png('05_final_read', v)
        if exppath:
            self.last_export = exppath
        save_json(os.path.join(self.bdir, 'final_readback.json'), v)
        self.ck.setdefault('stages', {})['05_final_read'] = {'status': 'done', 'at': now(), 'elapsed': round(dt, 1), 'fp': v.get('fp'), 'shot': shotpath, 'export': exppath}
        if '05_final_read' not in self.ck.get('order', []):
            self.ck.setdefault('order', []).append('05_final_read')
        self.ck['finalExport'] = exppath
        self.last_fp = v.get('fp', self.last_fp)
        self._save_ck()
        return self._final_gate()

    def _missing_labels(self, rb):
        """v3.24 (#1): plan labels that are missing from the readback at every measured anchor."""
        try:
            from lib import anchor_model as _am
        except Exception:
            return []
        rl = rb.get('labels') or []
        miss = []
        for lab in (self.plan.get('labels') or []):
            xy = (self.plan.get('pins') or {}).get(lab.get('ref'), {}).get(lab.get('pin'))
            if not xy:
                continue
            cands = _am.candidate_anchors(self.plan, lab)
            hit = False
            for (lead, ex, ey) in cands:
                for l in rl:
                    if l.get('net') == lab.get('net') and abs(l.get('x') - ex) < 0.8 and abs(l.get('y') - ey) < 0.8:
                        hit = True; break
                if hit:
                    break
            if not hit:
                miss.append(lab)
        return miss

    def _label_stub_repair(self, missing):
        """v3.24 (#1): auto-add a 30-long named wire stub from the pin (net name lands on the wire)."""
        from lib import anchor_model as _am
        stubs = []
        for lab in missing:
            xy = (self.plan.get('pins') or {}).get(lab.get('ref'), {}).get(lab.get('pin'))
            if not xy:
                continue
            rot = (self.plan.get('pinRot') or {}).get('%s.%s' % (lab.get('ref'), lab.get('pin')), 0)
            dx, dy = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}.get(rot, (1, 0))
            L = 30.0
            # v3.26 (Option A): NO net name on the stub wire -> avoids ONENETNAME ("one net multiple names").
            # The net name is still supplied by the original addNetLabel; the stub only bridges the pin.
            stubs.append({'net': None, 'x1': xy[0], 'y1': xy[1],
                          'x2': round(xy[0] + L * dx, 3), 'y2': round(xy[1] + L * dy, 3),
                          'ref': '%s.%s' % (lab.get('ref'), lab.get('pin')),
                          'planNet': lab.get('net')})
        if not stubs:
            return None
        js = jsgen.stage_label_stub(self.plan, stubs)
        v, dt, tmo = self._execute_with_recovery('05_label_repair', js, timeout=max(self.timeout, 120), kind='write')
        # v3.26: remember the stub anchors so that gate.labels_match_plan can accept them
        try:
            self._label_repairs = [{'net': s0.get('planNet'), 'ref': s0.get('ref', '').split('.')[0],
                                    'pin': s0.get('ref', '').split('.', 1)[1] if '.' in s0.get('ref', '') else '',
                                    'x': s0.get('x2'), 'y': s0.get('y2'), 'refPin': s0.get('ref')} for s0 in stubs]
            self.ck['labelRepairs'] = self._label_repairs
            self._save_ck()
        except Exception:
            pass
        self._record_stage('05_label_repair', v, dt, extra={'kind': 'label_stub_repair', 'stubs': len(stubs),
                                                             'refs': [s0.get('ref') for s0 in stubs],
                                                             'created': v.get('created'), 'fails': v.get('fails')})
        self.log('  LABEL GAP REPAIR: %d missing label(s) -> add %d wire stub(s): %s (created=%s fails=%s)' % (
            len(missing), len(stubs), ','.join(s0.get('ref') for s0 in stubs), v.get('created'), v.get('fails')))
        return v

    def _final_gate(self):
        rb = load_json(os.path.join(self.bdir, 'final_readback.json'), None)
        if rb is None:
            return self._fail('SCREENSHOT_FAIL', 'final_readback.json missing; cannot evaluate gate')
        calcs = load_json(os.path.join(HERE, 'inputs', 'TPS62933F-calculations.json'), None) if self.board == 'tps' else None
        allshots = [r.get('shot') for r in self.ck.get('stages', {}).values() if r.get('shot')]
        # v3.13: also count stage screenshots that exist in shots/ (block/place shots may be present on disk
        # but missing from a resumed/merged checkpoint record)
        try:
            for _fn in sorted(os.listdir(self.shots)):
                if _fn.endswith('.png'):
                    _pth = os.path.join(self.shots, _fn)
                    if _pth not in allshots:
                        allshots.append(_pth)
        except Exception:
            pass
        exppath = self.ck.get('finalExport') or self.last_export
        exppath = exppath if (exppath and os.path.isfile(exppath)) else None
        nonblank = bool(exppath) and png_nonblank(exppath)
        _fast = str(self.limits.get('checkMode') or 'final') == 'final'
        g = gate.evaluate(self.plan, rb, self.hash_ok,
                          {'final': exppath, 'final_size': os.path.getsize(exppath) if exppath else 0,
                           'final_nonblank': nonblank, 'all': allshots, 'fast_no_block_shots': _fast,
                           'label_repairs': (getattr(self, '_label_repairs', None) or self.ck.get('labelRepairs') or [])}, calcs)
        # v3.24 (#1): if the gate failed because some plan labels are missing from the readback, add ONE
        # wire stub per missing label (net name on a short named wire), re-read and re-gate ONCE.
        if (not g.get('drawing_gate_pass')) and not getattr(self, '_label_repair_done', False):
            _miss = self._missing_labels(rb)
            if _miss:
                self._label_repair_done = True
                try:
                    self._label_stub_repair(_miss)
                    return self._final_read_and_gate()
                except StageFailure as e:
                    self.log('  LABEL GAP REPAIR failed: %s' % str(e.message)[:200])
        g['planHash'] = self.planhash
        g['executorVersion'] = EXECUTOR_VERSION
        g['at'] = now()
        g['finalExport'] = exppath
        g['finalNonblank'] = nonblank
        _status, _done = self._board_status(g)
        g['productStatus'] = _status
        save_json(os.path.join(self.bdir, 'gate.json'), g)
        self.ck['status'] = 'done' if g['drawing_gate_pass'] else 'gate_failed'
        self.ck['gateStatus'] = g['status']
        self.ck['gateAt'] = now()
        self._record_policy(g.get('status') or ('PASS' if g.get('drawing_gate_pass') else 'FAIL'))
        self.ck['productStatus'] = _status
        self._save_ck()
        self._write_result(_status, gate=g)
        self.log('PRODUCT_STATUS %s  (passedBlocks=%d)' % (_status, len(_done)))
        self.log('GATE %s  drawing_pass=%s  selection=%s' % (g['status'], g['drawing_gate_pass'], g['selection_status']))
        for c in g['checks']:
            self.log('   %s %-38s %s' % ('PASS' if c['ok'] else ('BLOCKED' if c.get('scope')=='product' else 'FAIL'), c['name'], c['detail'][:160]))
        self._write_perf()
        return g

    def _write_perf(self):
        c = self.counters
        kinds = c['stageKind']
        dur = c['stageDurations']

        def wall(*ks):
            return round(sum(dur.get(k, 0) for k, v in kinds.items() if v in ks), 1)

        atom_ids = [s for s in self.stage_ids if s.startswith('03_atom_')]
        atom_done = [s for s in atom_ids if self.ck.get('stages', {}).get(s, {}).get('status') == 'done']
        perf = {
            'board': self.board, 'executorVersion': EXECUTOR_VERSION, 'planHash': self.planhash,
            'fresh': self.fresh, 'onlyFinal': self.only_final, 'at': now(),
            'evidence': 'mock/fake-eda' if self.is_mock else 'real-eda',
            'wallSec': round(time.time() - self.t_start, 1),
            'totalWall': round(time.time() - self.t_start, 1),
            'placeWall': wall('place'),
            'routeWall': wall('atom'),
            'blockCheckWall': wall('block_drc'),
            'ncAttrWall': wall('nc', 'attr'),
            'finalWall': wall('final'),
            'clearWall': wall('clear'),
            'counters': {
                'edaWriteInvokes': c['writeInvokes'], 'edaReadInvokes': c['readInvokes'], 'totalInvokes': c['invokes'],
                'invokes': c['invokes'],
                'fullDrcCalls': c['fullDrcCalls'], 'fullDrcTriggerStages': c['fullDrcTriggerStages'],
                'atomicTaskCount': len(atom_ids), 'atomicTaskDone': len(atom_done),
                'checkpointCount': len(self.ck.get('order', [])),
                'closeOpenCount': c['closeOpenCount'],
                'timeoutCount': c['timeouts'], 'recoveryCount': c['recoveries'],
                'skippedStages': c['skippedStages'],
                'llmCallsDuringReplay': llmguard.LlmGuard.count(),
                'atomicRoutineShots': c.get('atomicRoutineShots', 0), 'blockShots': c.get('blockShots', 0), 'diagShots': c.get('diagShots', 0),
                'repairAttempts': c.get('repairAttempts', 0), 'repairSucceeded': c.get('repairSucceeded', 0),
                'repairBlocks': c.get('repairBlocks', []), 'fpChangedAtCheck': c.get('fpChangedAtCheck', 0),
                'netBackboneExtraWires': c.get('netBackboneExtraWires', 0),
            },
            'screenshots': self._shot_inventory(),
            'policy': {'singleFresh': True, 'maxRepairsPerBlock': int(self.limits.get('maxRepairsPerBlock', 1)),
                       'netBackbone': bool(self.limits.get('netBackbone', True)),
                       'repairAttempts': c.get('repairAttempts', 0), 'repairSucceeded': c.get('repairSucceeded', 0),
                       'repairBlocks': c.get('repairBlocks', []), 'fpChangedAtCheck': c.get('fpChangedAtCheck', 0),
                       'mergeLabelAtoms': bool(self.limits.get('mergeLabelAtoms', True))},
            'timings': {k: round(v, 1) for k, v in dur.items()},
        }
        save_json(os.path.join(self.bdir, 'perf.json'), perf)


    # ------------------------------------------------------------------ status / result.json / DELIVERY.md (v3.3)
    def _board_status(self, gate_or_none=None, errorcode=None):
        """COMPLETE / COMPLETE_WITH_BLOCKED / PARTIAL / FAILED (per policy) + counts."""
        done_blocks = []
        for k2, rec in (self.ck or {}).get('stages', {}).items():
            if k2.startswith('03_blockdrc_') and rec.get('status') == 'done':
                done_blocks.append(k2[len('03_blockdrc_'):])
        if gate_or_none is not None:
            stt = gate_or_none.get('status')
            if stt == 'PASS':
                return 'COMPLETE', done_blocks
            if stt == 'PASS_WITH_BLOCKED':
                return 'COMPLETE_WITH_BLOCKED', done_blocks
            if stt == 'PASS_WITH_WARNINGS':
                return 'COMPLETE_WITH_WARNINGS', done_blocks
        return ('PARTIAL' if done_blocks else 'FAILED'), done_blocks

    def _failed_block_info(self, code, stage):
        failed = []
        blk = self._stage_block(stage) if stage else None
        refs = []
        try:
            dp = os.path.join(self.bdir, 'diagnostic_%s.json' % stage) if stage else None
            if dp and os.path.isfile(dp):
                dj = load_json(dp, {}) or {}
                for pr in dj.get('problems', []) or []:
                    m = re.search(r'\b([A-Z][A-Za-z0-9_]*\.[A-Za-z0-9_]+)\b', str(pr.get('message', '')) + ' ' + str(pr.get('path', '')))
                    if m and m.group(1) not in refs:
                        refs.append(m.group(1))
                blk = blk or dj.get('atom', {}).get('block')
        except Exception:
            pass
        if stage and '/shot' in str(stage) or (stage and '/diag' in str(stage)):
            failed.append({'block': blk, 'code': code, 'refs': refs, 'stage': stage})
        elif blk:
            failed.append({'block': blk, 'code': code, 'refs': refs[:12], 'stage': stage})
        return failed

    def _stage_block(self, sid):
        try:
            for st in self._stages_meta:
                if st['id'] == sid:
                    p = st.get('payload') or {}
                    return p.get('block') if isinstance(p, dict) else None
        except Exception:
            pass
        return None

    def _write_result(self, status, gate=None, code=None, message=None, failed=None):
        """Emit per-run result.json (policy fields) + DELIVERY.md; retained for success AND failure."""
        try:
            done = [k[len('03_blockdrc_'):] for k, rec in self.ck.get('stages', {}).items() if k.startswith('03_blockdrc_') and rec.get('status') == 'done']
            attempts = len(self._policy_prior()) + (1 if (self.fresh and not getattr(self, '_policy_recorded', False)) else 0)
            artifacts = []
            for fn in ('checkpoint.json', 'run.log', 'perf.json', 'gate.json', 'final_readback.json', 'error.json', 'page_precheck.json',
                       'board_precheck.json',
                       'autoroute-report.json',
                       'layout-quality.json',
                       'diagnostic_%s.json' % (self.ck.get('failedStage') or '')):
                if os.path.isfile(os.path.join(self.bdir, fn)):
                    artifacts.append(fn)
            shotdir = self.shots
            if os.path.isdir(shotdir):
                for fn in sorted(os.listdir(shotdir)):
                    if fn.endswith('.png'):
                        artifacts.append('shots/' + fn)
            res = {
                'schema': 'run-result/1', 'executorVersion': EXECUTOR_VERSION, 'board': self.board, 'planHash': self.planhash,
                'designReview': (gate or {}).get('designReview'),
                'status': status, 'gateStatus': (gate or {}).get('status') if gate else None,
                'errorCode': code, 'failedStage': (self.ck or {}).get('failedStage'), 'failedMessage': (message or '')[:600],
                'freshAttempts': attempts, 'localRepairs': self.counters.get('repairAttempts', 0),
                'repairBlocks': self.counters.get('repairBlocks', []),
                'completedBlocks': sorted(done), 'failedBlocks': failed or [],
                'completeProductCount': 1 if status == 'COMPLETE' else 0,
                'blockedCompleteCount': 1 if status == 'COMPLETE_WITH_BLOCKED' else 0,
                'partialProductCount': 1 if status == 'PARTIAL' else 0,
                'failedProductCount': 1 if status == 'FAILED' else 0,
                'artifacts': artifacts[:80], 'evidence': 'mock/fake-eda' if self.is_mock else 'real-eda',
                'boardPrecheck': (self.ck or {}).get('boardPrecheck'),
                'at': now(),
            }
            save_json(os.path.join(self.bdir, 'result.json'), res)
            lines = ['# DELIVERY — %s (%s)' % (self.board, EXECUTOR_VERSION), '',
                     '- status: **%s**' % status, '- planHash: `%s`' % self.planhash,
                     '- freshAttempts: %s · localRepairs: %s · completedBlocks: %s' % (res['freshAttempts'], res['localRepairs'], ', '.join(res['completedBlocks']) or '-'),
                     '- failedBlocks: %s' % (json.dumps(res['failedBlocks'], ensure_ascii=False) if res['failedBlocks'] else '-'),
                     '- gate: %s' % (res.get('gateStatus') or '-'), '- error: %s %s' % (code or '-', (message or '')[:300]),
                     '- evidence: %s' % res['evidence'], '', '## artifacts', '']
            lines += ['- ' + a for a in artifacts[:80]]
            design=res.get('designReview') or {}
            if design:
                lines += ['', '## Design review', '', design['status'], design['scope']]
                lines += ['- '+x['pin']+' '+x['rule']+' '+x['message'] for x in design['findings']]
            with open(os.path.join(self.bdir, 'DELIVERY.md'), 'w', encoding='utf-8') as f:
                f.write('\n'.join(lines) + '\n')
        except Exception as e:  # never let reporting break the run
            self.log('  [warn] result.json / DELIVERY.md write failed: %s' % str(e)[:160])

    # ------------------------------------------------------------------ policy history (single fresh)
    def _policy_prior(self):
        h = load_json(os.path.join(self.bdir, 'run_policy.json'), None) or {'attempts': []}
        return [a for a in h.get('attempts', []) if a.get('planHash') == self.planhash and str(a.get('pageUuid')) == str(self.plan.get('pageUuid'))]

    def _record_policy(self, outcome):
        if getattr(self, '_policy_recorded', False) or not self.fresh:
            return
        self._policy_recorded = True
        path = os.path.join(self.bdir, 'run_policy.json')
        h = load_json(path, None) or {'attempts': []}
        h.setdefault('attempts', []).append({
            'at': now(), 'outcome': outcome, 'planHash': self.planhash, 'pageUuid': self.plan.get('pageUuid'),
            'projectUuid': self.plan.get('projectUuid'), 'executorVersion': EXECUTOR_VERSION,
            'runId': (self.ck or {}).get('runId'), 'errorCode': ((self.ck or {}).get('error') or {}).get('code'),
            'failedStage': (self.ck or {}).get('failedStage'),
            'rule': 'single fresh + at most one local repair per functional block; no whole-page redraw / no PASS farming'})
        save_json(path, h)

    def _shot_inventory(self):
        inv = {'place': 0, 'atomRoutine': 0, 'block': 0, 'final': 0, 'diag': 0, 'other': 0, 'totalPng': 0}
        try:
            for fn in os.listdir(self.shots):
                if not fn.endswith('.png'):
                    continue
                inv['totalPng'] += 1
                if fn.startswith('02_place_'):
                    inv['place'] += 1
                elif fn.startswith('03_atom_') and fn.endswith('__diag.png'):
                    inv['diag'] += 1
                elif fn.startswith('03_atom_'):
                    inv['atomRoutine'] += 1
                elif fn.startswith('03_blockdrc_'):
                    inv['block'] += 1
                elif fn.startswith('05_final'):
                    inv['final'] += 1
                else:
                    inv['other'] += 1
        except Exception:
            pass
        return inv

    # ------------------------------------------------------------------ failures
    def _fail(self, code, message, stage=''):
        if self.ck is None:
            self.ck = self._new_ck()
        self.ck['status'] = 'failed'
        self.ck['error'] = {'code': code, 'message': str(message)[:800], 'stage': stage, 'at': now()}
        self.ck['failedStage'] = stage
        self.ck['failedMessage'] = str(message)[:800]
        try:
            self._save_ck()
        except Exception:
            pass
        save_json(os.path.join(self.bdir, 'error.json'), self.ck['error'])
        try:
            self._write_perf()
        except Exception:
            pass
        try:
            # BOARD_REQUIRED / BOARD_PRECHECK_UNAVAILABLE happen BEFORE any write (00_open read only):
            # they must NOT burn the single fresh attempt — the user can create the PCB / Board link
            # and retry the same page+plan.
            if code not in ('POLICY_STOP', 'BOARD_REQUIRED', 'BOARD_PRECHECK_UNAVAILABLE'):
                self._record_policy('FAILED')
        except Exception:
            pass
        _status, _done = self._board_status(None)
        self.ck['productStatus'] = _status
        try:
            self._write_result(_status, code=code, message=str(message), failed=self._failed_block_info(code, stage))
        except Exception:
            pass
        self.log('FAILED %s at %s: %s  (productStatus=%s; completedBlocks=%s)' % (code, stage, str(message)[:400], _status, ','.join(_done) or '-'))
        return {'board': self.board, 'status': 'FAIL', 'drawing_gate_pass': False, 'errorCode': code,
                'failedStage': stage, 'failedMessage': str(message)[:800], 'checks': [], 'productStatus': _status}


# ----------------------------------------------------------------------------- CLI
def _parse_args(argv=None):
    ap = argparse.ArgumentParser(description='executor '+EXECUTOR_VERSION+' — generic plan entry + legacy board entry')
    ap.add_argument('--plan', default=None, help='path to ANY plan JSON (generic entry; board/project/page ids come from the plan)')
    ap.add_argument('--board', choices=['f407', 'tps', 'both'], default=None, help='legacy sample entry (uses canonical plans/)')
    ap.add_argument('--session', default=None, help='lceda-pro session id (else LCEDA_SESSION / config.json.sessionId)')
    ap.add_argument('--cli', default=None, help='lceda-pro executable path (else LCEDA_CLI / config.json.cli)')
    ap.add_argument('--out', default=None, help='output directory (one per run; never overwrites plan/canonical)')
    ap.add_argument('--new-blank', action='store_true', help='start a tree-v1 plan on an empty page only. No delete. Use an empty output directory.')
    ap.add_argument('--canvas-trees', action='store_true', help='use one canvas write per tree on a new blank page. Requires --new-blank. Never switch backends after a partial write.')
    ap.add_argument('--fresh', action='store_true', help='start a new run; requires --allow-clear to actually clear the page')
    ap.add_argument('--allow-clear', action='store_true', help='explicit permission to clear the target page (only with --fresh)')
    ap.add_argument('--timeout', type=int, default=None, help='per-invoke timeout seconds (default config.timeoutSec)')
    ap.add_argument('--only-final', action='store_true', help='only run the final readback + gate')
    ap.add_argument('--block-atoms', action='store_true', help='FAST: one atom per function block (all labels/wires of a block in ONE write invoke + ONE local check)')
    ap.add_argument('--max-repairs-per-block', type=int, default=None, help='POLICY: max local repairs per functional block (default 1; higher values are NOT recommended)')
    ap.add_argument('--autoroute', action='store_true', help='rc27.3: after compact layout, build orthogonal continuous wires from targetNetlist for a wire-less plan (opt-in; fail closed on ROUTE_*)')
    return ap.parse_args(argv)


def _load_specs(args, cfg):
    """Return (specs, outroot).  spec = {'board','plan','plan_path'}."""
    if args.plan:
        p = os.path.abspath(args.plan)
        plan = load_json(p, None)
        if plan is None:
            print(json.dumps({'ok': False, 'error': {'code': 'PLAN_INVALID', 'message': 'cannot read plan: %s' % p}}, ensure_ascii=False))
            sys.exit(1)
        issues, stats = plancheck.validate_plan(plan)
        if issues:
            print(json.dumps({'ok': False, 'error': {'code': 'PLAN_INVALID', 'message': 'plan validation failed (%d issues)' % len(issues), 'issues': issues[:50]}}, ensure_ascii=False, indent=1))
            sys.exit(1)
        board = str(plan.get('board') or 'plan')
        outroot = os.path.abspath(args.out) if args.out else os.path.join(os.getcwd(), 'out-' + board)
        return [{'board': board, 'plan': plan, 'plan_path': p}], outroot
    if args.board:
        boards = ['f407', 'tps'] if args.board == 'both' else [args.board]
        outroot = os.path.abspath(args.out) if args.out else os.path.join(HERE, cfg.get('outDir', 'out'))
        specs = []
        for b in boards:
            pp = os.path.join(HERE, cfg['boards'][b]['plan'])
            specs.append({'board': b, 'plan': load_json(pp), 'plan_path': pp})
        return specs, outroot
    print(json.dumps({'ok': False, 'error': {'code': 'CLI_USAGE', 'message': 'use --plan <plan.json> (generic) or --board f407|tps|both (legacy sample)'}}, ensure_ascii=False))
    sys.exit(2)


def main(argv=None):
    args = _parse_args(argv)
    cfg = load_json(os.path.join(HERE, 'config.json'))
    cli = args.cli or os.environ.get('LCEDA_CLI') or cfg['cli']
    # ---- fail-closed argument checks BEFORE touching EDA
    if args.fresh and not args.allow_clear:
        print(json.dumps({'ok': False, 'error': {'code': 'CLEAR_NOT_ALLOWED', 'message': '--fresh requires --allow-clear (explicit permission to clear the target page). Nothing was written.'}}, ensure_ascii=False))
        sys.exit(1)
    if args.allow_clear and not args.fresh:
        print(json.dumps({'ok': False, 'error': {'code': 'CLI_USAGE', 'message': '--allow-clear is only meaningful together with --fresh'}}, ensure_ascii=False))
        sys.exit(2)
    specs, outroot = _load_specs(args, cfg)
    if args.canvas_trees and not args.new_blank:
        print(json.dumps(dict(ok=False,error='CANVAS_REQUIRES_NEW_BLANK')))
        sys.exit(2)
    cfg['canvasTrees']=args.canvas_trees
    if args.new_blank:
        if (not args.plan or args.board or args.fresh or args.allow_clear or args.only_final or args.autoroute or
                len(specs)!=1 or specs[0]['plan'].get('wireMode')!='tree-v1'):
            print(json.dumps(dict(ok=False,error='NEW_BLANK_REQUIRES_TREE_PLAN')))
            sys.exit(2)
        if os.path.exists(outroot) and (not os.path.isdir(outroot) or os.listdir(outroot)):
            print(json.dumps(dict(ok=False,error='OUTPUT_NOT_EMPTY')))
            sys.exit(2)
        args.fresh=True
    os.makedirs(outroot, exist_ok=True)
    if not cli:
        print(json.dumps({'ok': False, 'error': {'code': 'EDA_CLI_MISSING', 'message': 'no lceda-pro executable configured: pass --cli <path> or set LCEDA_CLI (config.json.cli is empty in the release package)'}}, ensure_ascii=False))
        sys.exit(2)
    sess = args.session or os.environ.get('LCEDA_SESSION') or cfg.get('sessionId')
    try:
        eda = Eda(cli, sess, cfg.get('timeoutSec', 180))
        eda.resolve_session()
    except EdaError as e:
        print(json.dumps({'ok': False, 'error': {'code': 'EDA_UNAVAILABLE', 'message': str(e)[:400]}}, ensure_ascii=False))
        sys.exit(2)
    gates = {}
    for sp in specs:
        br = BoardRun(eda, sp['board'], cfg, outroot, plan=sp['plan'], plan_path=sp['plan_path'],
                      fresh=args.fresh, allow_clear=args.allow_clear, timeout_override=args.timeout, only_final=args.only_final)
        if args.max_repairs_per_block is not None:
            br.limits['maxRepairsPerBlock'] = max(0, int(args.max_repairs_per_block))
        if getattr(args, 'block_atoms', False):
            br.limits['blockAtoms'] = True
        if getattr(args, 'autoroute', False):
            br.cfg['autoRoute'] = True
        try:
            gates[sp['board']] = br.run()
        except Exception as e:  # never crash without machine-readable info
            gates[sp['board']] = {'board': sp['board'], 'status': 'FAIL', 'drawing_gate_pass': False, 'errorCode': 'EXECUTION_FAIL', 'failedStage': '', 'failedMessage': str(e)[:600], 'checks': []}
    boards = [sp['board'] for sp in specs]
    overall = {
        'at': now(), 'executorVersion': EXECUTOR_VERSION, 'session': eda.session, 'boards': boards,
        'evidence': 'mock/fake-eda' if getattr(eda, 'is_fake', False) else 'real-eda',
        'gates': {b: {k: gates[b].get(k) for k in ('status', 'drawing_gate_pass', 'selection_status', 'selection_blocked', 'planHash', 'errorCode', 'failedStage', 'failedMessage', 'productStatus', 'designReview')} for b in boards},
        'drawing_pass': all(g.get('drawing_gate_pass') for g in gates.values()),
    }
    overall.update(aggregate(gates))
    if not overall['drawing_pass']:
        overall['errorCodes'] = [g.get('errorCode') for g in gates.values() if g.get('errorCode')]
    save_json(os.path.join(outroot, 'gate_summary.json'), overall)
    print('\n===== SUMMARY =====')
    print(json.dumps(overall, ensure_ascii=False, indent=1))
    sys.exit(0 if overall['drawing_pass'] else 1)


if __name__ == '__main__':
    main()
