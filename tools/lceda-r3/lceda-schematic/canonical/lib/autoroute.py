# -*- coding: utf-8 -*-
"""autoroute.py — deterministic orthogonal continuous routing from targetNetlist (rc27.3).

Takes a *wire-less* (or wire+label plan whose wires were not yet generated) lafter layout:
  * every net with >= 2 pins is routed as a tree on a 5-unit orthogonal grid with A*;
  * obstacles: part bodies (expanded by `clearance`), keepouts, all pins, remaining label
    auto-leads, label text boxes and previously routed wires of OTHER nets (no shared node ->
    no crossing / touching);
  * a wire may join its own net's tree anywhere (T junction);
  * the per-pin labels of routed nets are removed (their 30-lead is replaced by a real wire);
    single-pin nets keep their labels;
  * labels/flags of untouched nets are never changed;
  * result is deterministic and bounded (routeMaxExpansions per A*).
Fail closed: ROUTE_FAILED / ROUTE_NO_PORT / ROUTE_VALIDATION_FAILED; never a partial / unsafe plan.
"""
import copy
import heapq
import math
import time

ROT_DIR = {0: (1.0, 0.0), 90: (0.0, 1.0), 180: (-1.0, 0.0), 270: (0.0, -1.0)}
DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1)]

SCHEMA = 'autoroute-report/1'
DEFAULTS = {
    'routeGrid': 5.0,
    'routeClearance': 5.0,
    'routeLead': 10.0,
    'routeMaxExpansions': 250000,
    'routeTurnPenalty': 2.0,
    'routeEdgeMargin': 5.0,
}


def _cfg(cfg, key):
    try:
        v = (cfg or {}).get(key)
        if v is not None:
            return float(v)
    except Exception:
        pass
    return float(DEFAULTS[key])


# ---------------------------------------------------------------------------- static obstacle raster

class _Grid:
    def __init__(self, plan, g, clearance, edge_margin, routed_nets):
        self.g = g
        self.clearance = clearance
        pb = plan['pageBounds']
        self.pb = pb
        self.i0 = int(math.ceil((pb[0] + edge_margin) / g - 1e-9))
        self.i1 = int(math.floor((pb[2] - edge_margin) / g + 1e-9))
        self.j0 = int(math.ceil((pb[1] + edge_margin) / g - 1e-9))
        self.j1 = int(math.floor((pb[3] - edge_margin) / g + 1e-9))
        self.nx = self.i1 - self.i0 + 1
        self.ny = self.j1 - self.j0 + 1
        if min(self.nx, self.ny) < 1 or self.nx*self.ny > 4000000:
            raise ValueError("ROUTE_GRID_SIZE: invalid bounds or grid too fine")
        self.blocked = bytearray(self.nx * self.ny)
        self._raster_static(plan, routed_nets)

    def mark_stems(self,plan):
        # bodyBBox may omit the outer row (e.g. VINA and PG of TPS63020).
        for ref,pm in plan['pins'].items():
            x0,y0,x1,y1=plan['bodies'][ref]
            for pn,(x,y) in pm.items():
                d=plan['pinRot'][ref+'.'+pn]
                end={180:(max(x,x0),y),0:(min(x,x1),y),90:(x,min(y,y1)),270:(x,max(y,y0))}[d]
                self.cause=('PIN_STEM',ref+'.'+pn)
                self.mark_seg((x,y),end,self.clearance)

    def idx(self, i, j):
        return (i-self.i0)*self.ny + (j-self.j0)

    def ij(self, node):
        i,j=divmod(node,self.ny)
        return i+self.i0,j+self.j0

    def inb(self, i, j):
        return self.i0 <= i <= self.i1 and self.j0 <= j <= self.j1

    def xy(self, i, j):
        return i * self.g, j * self.g

    def mark_rect(self, x0, y0, x1, y1):
        g = self.g
        ia = max(self.i0, int(math.ceil((x0 - 1e-9) / g)))
        ib = min(self.i1, int(math.floor((x1 + 1e-9) / g)))
        ja = max(self.j0, int(math.ceil((y0 - 1e-9) / g)))
        jb = min(self.j1, int(math.floor((y1 + 1e-9) / g)))
        ny = self.ny
        for i in range(ia, ib + 1):
            for j in range(ja, jb + 1):
                self.blocked[self.idx(i,j)] = 1

    def mark_disc(self, cx, cy, r):
        g = self.g
        ia = max(self.i0, int(math.floor((cx - r) / g)))
        ib = min(self.i1, int(math.ceil((cx + r) / g)))
        ja = max(self.j0, int(math.floor((cy - r) / g)))
        jb = min(self.j1, int(math.ceil((cy + r) / g)))
        r2 = r * r
        for i in range(ia, ib + 1):
            x = i * g
            for j in range(ja, jb + 1):
                y = j * g
                if (x - cx) ** 2 + (y - cy) ** 2 <= r2 + 1e-9:
                    self.blocked[self.idx(i, j)] = 1

    def mark_seg(self, a, b, r):
        from . import clearance as _cl
        g = self.g
        ia = max(self.i0, int(math.floor((min(a[0], b[0]) - r) / g)))
        ib = min(self.i1, int(math.ceil((max(a[0], b[0]) + r) / g)))
        ja = max(self.j0, int(math.floor((min(a[1], b[1]) - r) / g)))
        jb = min(self.j1, int(math.ceil((max(a[1], b[1]) + r) / g)))
        for i in range(ia, ib + 1):
            x = i * g
            for j in range(ja, jb + 1):
                y = j * g
                if _cl._seg_pt_dist(a, b, (x, y)) <= r + 1e-9:
                    self.blocked[self.idx(i, j)] = 1

    def _raster_static(self, plan, routed_nets):
        from . import offline as _off, textmodel as _tm
        cl = self.clearance
        for ref,r in (plan.get('bodies') or {}).items():
            self.cause=('BODY',ref)
            if isinstance(r, list) and len(r) == 4:
                self.mark_rect(r[0] - cl, r[1] - cl, r[2] + cl, r[3] + cl)
        for k in plan.get('keepouts') or []:
            rr = k.get('rect') if isinstance(k, dict) else None
            if isinstance(rr, list) and len(rr) == 4:
                self.cause=("KEEPOUT",k.get("id"))
                self.mark_rect(rr[0] - cl, rr[1] - cl, rr[2] + cl, rr[3] + cl)
        # pins are obstacles for path interior (exact endpoint is handled by connectors)
        for ref, pm in (plan.get('pins') or {}).items():
            for pn, xy in (pm or {}).items():
                if isinstance(xy, list) and len(xy) == 2:
                    # a pin is a POINT obstacle: even an off-grid pin (e.g. y=368.5) must block
                    # the nearest grid nodes or a wire could run exactly through the pin
                    self.cause=("PIN",ref+"."+pn)
                    self.mark_disc(xy[0], xy[1], max(cl, self.g * 0.75))
        # remaining labels (single-pin nets): their auto-leads + text boxes
        for lab in plan.get('labels') or []:
            try:
                self.cause=("LABEL",lab.get("net"))
                a, b = _off.label_auto_wire(plan, lab)
                self.mark_seg((a[0], a[1]), (b[0], b[1]), cl)
            except Exception:
                pass
            try:
                box, _ = _tm.label_text_box(plan, lab)
                if box:
                    self.mark_rect(box[0] - cl, box[1] - cl, box[2] + cl, box[3] + cl)
            except Exception:
                pass
        # flags bounding boxes
        for f in plan.get('flags') or []:
            try:
                self.cause=('FLAG',f.get('net'))
                self.mark_rect(f['x'] - 10 - cl, f['y'] - cl, f['x'] + 10 + cl, f['y'] + 19 + cl)
            except Exception:
                pass


# ---------------------------------------------------------------------------- connector helpers

def _cand_nodes(g, px, py, rot, lead, grid):
    dx, dy = ROT_DIR.get(int(rot), (1.0, 0.0))
    portx, porty = px + dx * lead, py + dy * lead
    bi = int(round(portx / g)); bj = int(round(porty / g))
    out = []
    for di in range(-2, 3):
        for dj in range(-2, 3):
            i, j = bi + di, bj + dj
            if not grid.inb(i, j):
                continue
            out.append((math.hypot(i * g - portx, j * g - porty), i, j))
    out.sort()
    return [(i, j) for _, i, j in out]


def _connector_points(px, py, rot, i, j, g):
    """Orthogonal connector: pin -> (outward) -> grid node (i,j).  Returns list or None."""
    dx, dy = ROT_DIR.get(int(rot), (1.0, 0.0))
    nx, ny = i * g, j * g
    if dx != 0:
        if (nx - px) * dx <= 1e-9:       # must leave the pin outward
            return None
        pts = [(px, py), (nx, py), (nx, ny)]
    else:
        if (ny - py) * dy <= 1e-9:
            return None
        pts = [(px, py), (px, ny), (nx, ny)]
    out = [pts[0]]
    for p in pts[1:]:
        if abs(p[0] - out[-1][0]) > 1e-9 or abs(p[1] - out[-1][1]) > 1e-9:
            out.append(p)
    return out


def _connector_static_ok(cpts, px, py, plan, clearance, g, edge_margin, why=None):
    def reject(kind,source):
        if why is not None:why.append((kind,source))
        return False
    from . import offline as _off, clearance as _cl
    pb = plan['pageBounds']
    bodies = plan.get('bodies') or {}
    pins = plan.get('pins') or {}
    for k in range(len(cpts) - 1):
        a, b = cpts[k], cpts[k + 1]
        # bounds
        if (min(a[0], b[0]) < pb[0] + edge_margin - 1e-9 or max(a[0], b[0]) > pb[2] - edge_margin + 1e-9
                or min(a[1], b[1]) < pb[1] + edge_margin - 1e-9 or max(a[1], b[1]) > pb[3] - edge_margin + 1e-9):
            return reject('FRAME_MARGIN',pb)
        for rname, r in bodies.items():
            if not (isinstance(r, list) and len(r) == 4):
                continue
            if _off._seg_rect_len(a, b, r) > 0.01:
                return reject('BODY',rname)
            d = _cl._seg_rect_dist(a, b, r)
            if d < clearance - 1e-9:
                # allowed only when this endpoint is a pin of this body and the segment does not enter it
                own = False
                for pn, xy in (pins.get(rname) or {}).items():
                    if (abs(a[0] - xy[0]) < 1e-6 and abs(a[1] - xy[1]) < 1e-6) or (abs(b[0] - xy[0]) < 1e-6 and abs(b[1] - xy[1]) < 1e-6):
                        own = True; break
                if not own:
                    return reject('BODY_CLEARANCE',rname)
        # other pins (excluding the connector's own pin)
        for rname, pm in pins.items():
            for pn, xy in (pm or {}).items():
                if not (isinstance(xy, list) and len(xy) == 2):
                    continue
                if abs(xy[0] - px) < 1e-6 and abs(xy[1] - py) < 1e-6:
                    continue
                if (abs(a[0] - xy[0]) < 1e-6 and abs(a[1] - xy[1]) < 1e-6) or (abs(b[0] - xy[0]) < 1e-6 and abs(b[1] - xy[1]) < 1e-6):
                    continue
                if _cl._seg_pt_dist(a, b, xy) < clearance - 1e-9:
                    return reject('PIN_CLEARANCE',rname+'.'+pn)
        for lab in plan.get('labels') or []:
            try:
                la, lb = _off.label_auto_wire(plan, lab)
            except Exception:
                continue
            if _cl._seg_seg_dist(a, b, (la[0], la[1]), (lb[0], lb[1])) < clearance - 1e-9:
                return reject('LABEL_LEAD',lab.get('net'))
        for kk in plan.get('keepouts') or []:
            rr = kk.get('rect') if isinstance(kk, dict) else None
            if isinstance(rr, list) and len(rr) == 4 and _cl._seg_rect_dist(a, b, rr) < clearance - 1e-9:
                return reject('KEEPOUT',kk.get('id'))
    return True



def _port_diagnostics(grid, plan, pin, cands, owner, margin, stems, nets):
    """Replay only on failure. Record the first blocking mark at each candidate."""
    from collections import Counter
    from copy import copy
    g=grid.g
    px,py=pin['xy']
    wanted={grid.idx(i,j) for i,j in cands}
    causes={}
    replay=copy(grid)
    class Probe:
        def __setitem__(self,index,value):
            if index in wanted:causes.setdefault(index,replay.cause)
    replay.blocked=Probe()
    replay._raster_static(plan,nets)
    if stems:replay.mark_stems(plan)
    details=[]
    for i,j in cands:
        node=grid.idx(i,j)
        pts=_connector_points(px,py,pin['rot'],i,j,g)
        if not pts:kind,source='WRONG_DIRECTION',pin['rot']
        elif grid.blocked[node]:kind,source=causes.get(node,('STATIC',None))
        elif node in owner and owner[node]!=plan['targetNetlist'][pin['ref']+'.'+pin['pin']]:
            kind,source='RESERVED_NET',owner[node]
        else:
            why=[]
            _connector_static_ok(pts,px,py,plan,grid.clearance,g,margin,why)
            kind,source=why[0] if why else ('UNKNOWN',None)
        row=dict(xy=grid.xy(i,j),kind=kind,source=source)
        if kind.startswith('PIN'):row['net']=plan['targetNetlist'].get(source)
        details.append(row)
    counts=dict(Counter(x['kind'] for x in details)) if details else dict(NO_GRID_IN_FRAME=1)
    return dict(phase='PORT_RESERVATION',pinXY=pin['xy'],bounds=grid.pb,counts=counts,candidates=details)


# ---------------------------------------------------------------------------- A*

def _astar(tree, goals, grid, owner, net, max_expansions, turn_penalty, jitter=0.0, seed=0, ignore_owner=False, allow_cross=False, noncrossable=None, vertices=None, crossing_cost=0):
    """Multi-source A*: from any node in `tree` to any node in `goals` (set).  Returns node list."""
    g = grid.g
    ny = grid.ny
    i0 = grid.i0
    j0 = grid.j0

    # Compact directional states. Preserve floating-point priorities and queue order.
    from array import array
    targets=[grid.ij(gid) for gid in goals]
    def h(nid):
        i,j=grid.ij(nid)
        best=None
        for gi,gj in targets:
            val=abs(i-gi)+abs(j-gj)
            if best is None or val<best:best=val
        return best or 0
    size=len(grid.blocked)*4
    dense=size<=800000
    if dense:
        dist=array('d',[1e18])*size
        came=array('i',[-1])*size
    else:
        dist={};came={}
    heap = []
    cnt = 0
    for s in sorted(tree):
        for d in range(4):
            st = s*4+d
            dist[st] = 0.0
            came[st] = -1
            heapq.heappush(heap, (h(s), 0.0, cnt, s, d)); cnt += 1
    expansions = 0
    goal_hit = None
    while heap:
        f, dg, _, nid, d = heapq.heappop(heap)
        if dist[nid*4+d] != dg:
            continue
        if nid in goals:
            goal_hit = nid*4+d
            break
        expansions += 1
        if expansions > max_expansions:
            return None, expansions
        i, j = grid.ij(nid)
        for d2, (di, dj) in enumerate(DIRS):
            ni, nj = i + di, j + dj
            if ni < i0 or ni > grid.i1 or nj < j0 or nj > grid.j1:
                continue
            n2 = grid.idx(ni,nj)
            if grid.blocked[n2]:
                continue
            ow = owner.get(n2)
            if (not ignore_owner) and ow is not None and ow != net:
                # crossing mode: a wire may pass STRAIGHT over an interior node of another net's
                # wire (standard schematic crossover without junction).  Never at a vertex /
                # connector node and never with a turn (which would look like a T / connection).
                if not allow_cross:
                    continue
                if noncrossable and n2 in noncrossable:
                    continue
                if vertices and n2 in vertices:
                    continue
                if d2 != d:
                    continue
            if (not ignore_owner) and allow_cross and owner.get(nid) not in (None, net) and d2 != d:
                continue
            step_cost = 1.0 + (crossing_cost if ow not in (None, net) else 0.0)
            if jitter > 0:
                # deterministic pseudo-random tie-break (no rng state): encourages different
                # equivalent-looking routes across attempts
                hsh = ((n2 * 2654435761) ^ (seed * 40503)) & 0xffffffff
                step_cost += jitter * ((hsh % 1000) / 1000.0)
            nd = dg + step_cost + (turn_penalty if d2 != d else 0.0)
            st2 = n2*4+d2
            if nd < (dist[st2] if dense else dist.get(st2,1e18)):
                dist[st2] = nd
                came[st2] = nid*4+d
                heapq.heappush(heap, (nd + h(n2), nd, cnt, n2, d2)); cnt += 1
    if goal_hit is None:
        return None, expansions
    # reconstruct node ids
    nodes = []
    st = goal_hit
    while st != -1:
        nodes.append(st//4)
        st = came[st]
    nodes.reverse()
    return nodes, expansions


def _dedupe(pts):
    out = []
    for p in pts:
        if not out or abs(p[0] - out[-1][0]) > 1e-9 or abs(p[1] - out[-1][1]) > 1e-9:
            out.append(p)
    return out


def _pts_flat(pts):
    flat = []
    for p in pts:
        flat.extend([round(p[0], 3), round(p[1], 3)])
    return flat


def _merged_polyline(points):
    """Drop collinear middle points from an orthogonal polyline."""
    p = _dedupe(points)
    if len(p) < 3:
        return p
    out = [p[0]]
    for i in range(1, len(p) - 1):
        a, b, c = out[-1], p[i], p[i + 1]
        if abs(a[0] - b[0]) < 1e-9 and abs(b[0] - c[0]) < 1e-9:
            continue
        if abs(a[1] - b[1]) < 1e-9 and abs(b[1] - c[1]) < 1e-9:
            continue
        out.append(b)
    out.append(p[-1])
    return out


# ---------------------------------------------------------------------------- main

def autoroute(plan, cfg=None):
    """Return (new_plan_or_None, report)."""
    cfg = cfg or {}
    t0 = time.time()
    rep = {'schema': SCHEMA, 'ok': False, 'status': 'BLOCKED', 'cfg': {k: _cfg(cfg, k) for k in DEFAULTS}}
    if plan.get('wires'):
        rep['errorCode'] = 'ROUTE_NOT_NEEDED'
        rep['note'] = 'plan already has wires; autoroute does not rewrite existing wiring'
        return None, rep
    g = _cfg(cfg, 'routeGrid')
    clearance = _cfg(cfg, 'routeClearance')
    lead = _cfg(cfg, 'routeLead')
    max_exp = int(_cfg(cfg, 'routeMaxExpansions'))
    turn_penalty = _cfg(cfg, 'routeTurnPenalty')
    edge_margin = _cfg(cfg, 'routeEdgeMargin')

    tn = plan.get('targetNetlist') or {}
    pins = plan.get('pins') or {}
    pinrot = plan.get('pinRot') or {}
    netpins = {}
    for ref, pm in pins.items():
        for pn, xy in (pm or {}).items():
            net = tn.get('%s.%s' % (ref, pn), '')
            if net:
                netpins.setdefault(net, []).append({'ref': ref, 'pin': pn, 'xy': (float(xy[0]), float(xy[1])), 'rot': pinrot.get('%s.%s' % (ref, pn), 0)})
    routed_nets = {n: v for n, v in netpins.items() if len(v) >= 2}
    if not routed_nets:
        rep['errorCode'] = 'ROUTE_NOT_NEEDED'
        rep['note'] = 'no multi-pin net to route'
        return None, rep
    rep['routableNets'] = sorted(routed_nets)
    rep['netPinCounts'] = {n: len(v) for n, v in routed_nets.items()}
    rep['grid'] = g
    rep['clearance'] = clearance
    rep['lead'] = lead

    newp = copy.deepcopy(plan)
    # drop labels that belong to routed nets (a routed net is carried by actual wires)
    newp['labels'] = [l for l in (newp.get('labels') or []) if l.get('net') not in routed_nets]
    # mark the routed pins for the label removal: keep only labels whose net is NOT routed.
    n_lab_removed = len(plan.get('labels') or []) - len(newp.get('labels') or [])
    rep['labelsRemoved'] = n_lab_removed

    if not all(map(math.isfinite, (g,clearance,edge_margin,lead,turn_penalty))) or min(g,clearance,lead)<=0 or min(edge_margin,turn_penalty)<0:
        return None,dict(rep,errorCode="ROUTE_INVALID_CONFIG")
    try:
        grid = _Grid(newp, g, clearance, edge_margin, set(routed_nets))
        if cfg.get('cleanTrees'): grid.mark_stems(newp)
    except ValueError as e:
        return None,dict(rep,errorCode="ROUTE_GRID_SIZE",blockedReason=str(e))
    owner = {}            # grid node idx -> net that owns a wire through it
    noncrossable = set()  # connector / reserved nodes: never crossable
    vertices = set()      # wire vertices of routed nets: crossing at a vertex is forbidden
    conn_occ = {}         # additional nodes occupied by connector segments (net)
    from . import clearance as _cl
    wires = []            # new wire dicts (to append)

    # order: most-constrained nets first?  small (2-3 pin) nets first, GND last. Deterministic.
    _forced = cfg.get('routeNetOrder') if isinstance(cfg.get('routeNetOrder'), list) else None
    if _forced:
        ordered = [n for n in _forced if n in routed_nets] + [n for n in sorted(routed_nets) if n not in _forced]
    else:
        ordered = sorted(routed_nets, key=lambda n: (len(routed_nets[n]) >= 12, len(routed_nets[n]) if len(routed_nets[n]) < 12 else -len(routed_nets[n]), n))
    rep['netOrder'] = ordered
    used_expansions = 0
    per_net = {}

    # ---- precompute connectors for all routed nets and reserve a small ring around each connector
    # node for its net.  Without the reservation, an earlier net's wire can wall in a later pin's
    # connector node (U1/TYPE-C style dense pin rows) and the A* search gets boxed into a pocket.
    conn_by_net = {}
    for net in ordered:
        pr = sorted(routed_nets[net], key=lambda p: (p['ref'], p['pin']))
        conns = []
        for p in pr:
            px, py = p['xy']
            cands = _cand_nodes(g, px, py, p['rot'], lead, grid)
            chosen = None
            for (i, j) in cands:
                pts = _connector_points(px, py, p['rot'], i, j, g)
                if not pts:
                    continue
                nid = grid.idx(i, j)
                if grid.blocked[nid]:
                    continue
                ow = owner.get(nid)
                if ow is not None and ow != net:
                    continue
                if not _connector_static_ok(pts, px, py, newp, clearance, g, edge_margin):
                    continue
                chosen = (nid, pts)
                break
            if chosen is None:
                rep['errorCode'] = 'ROUTE_NO_PORT'
                rep['diagnostics'] = _port_diagnostics(grid,newp,p,cands,owner,edge_margin,cfg.get('cleanTrees'),set(routed_nets))
                rep['failedNet'] = net
                rep['failedPin'] = '%s.%s' % (p['ref'], p['pin'])
                rep['blockedReason'] = 'ROUTE_NO_PORT: no collision-free grid connection for pin %s.%s of net %s' % (p['ref'], p['pin'], net)
                rep['seconds'] = round(time.time() - t0, 3)
                return None, rep
            conns.append({'node': chosen[0], 'pts': chosen[1], 'pin': p})
        conn_by_net[net] = conns
        for c in conns:
            nid = c['node']
            if owner.get(nid) in (None, net):
                owner[nid] = net
            noncrossable.add(nid)
            ci, cj = grid.ij(nid)
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    ni, nj = ci + di, cj + dj
                    if grid.inb(ni, nj):
                        n2 = grid.idx(ni, nj)
                        if not grid.blocked[n2] and owner.get(n2) in (None, net):
                            owner[n2] = net
                            noncrossable.add(n2)
    for net in ordered:
        conns = conn_by_net[net]
        pr = sorted(routed_nets[net], key=lambda p: (p['ref'], p['pin']))
        count_before=len(wires)
        remaining=list(conns)
        span=cfg.get('routeIslandLimits',{}).get(net)
        while remaining:
            conns=[remaining.pop(0)]
            # Only an explicitly listed global rail may use several local named trees.
            for anchor in conns:
                for other in list(remaining):
                    tags=cfg.get('routeGroups',{})
                    def tag(c):return tags.get(c['pin']['ref']+'.'+c['pin']['pin'])
                    chosen=tag(anchor)
                    if chosen!=tag(other):continue
                    if chosen is not None or span is None or math.dist(anchor['pin']['xy'],other['pin']['xy'])<=span:
                        conns.append(other);remaining.remove(other)
            if len(conns)==1:
                c=conns[0]
                wires.append(dict(net=net,pts=_pts_flat(c['pts']),why='local rail '+net,batch=None))
                _mark_connector_owner(grid,c['pts'],net,owner,clearance,noncrossable)
                continue
            # A deterministic starting pin. Quality mode may start near the median.
            if cfg.get('routeCentral'):
                conns = sorted(conns, key=lambda a:sum(math.dist(a['pin']['xy'],b['pin']['xy']) for b in conns))
            root = conns[0]
            tree = {root['node']}
            pending = conns[1:]
            # ---- grow the tree: connect pins in order of increasing distance to tree (deterministic)
            connected_nodes = {root['node']}
            # reserve connectors of pending pins so tree wires don't stomp over them unless attaching there
            pending_nodes = {c['node'] for c in pending}
            first_wire = True
            while pending:
                # pick nearest pending pin to the tree (by bbox/manhattan on node coordinates)
                def dist_to_tree(c):
                    ci, cj = grid.ij(c['node'])
                    return min(abs(ci - grid.ij(t)[0]) + abs(cj - grid.ij(t)[1]) for t in tree)
                pending.sort(key=lambda c: (dist_to_tree(c), c['pin']['ref'], c['pin']['pin']))
                target = pending[0]
                # A* goal nodes: target connector node (maybe other connector nodes of same pin; only one here)
                goal = {target['node']}
                path_nodes, exp = _astar(tree, goal, grid, owner, net, max_exp, turn_penalty,
                                         jitter=float(cfg.get('routeJitter', 0.0) or 0.0), seed=int(cfg.get('routeSeed', 0) or 0),
                                         ignore_owner=False,
                                         allow_cross=bool(cfg.get('routeAllowCross', True)),
                                         noncrossable=noncrossable, vertices=vertices, crossing_cost=cfg.get("routeCrossPenalty",0))
                used_expansions += exp
                if path_nodes is None:
                    rep['errorCode'] = 'ROUTE_FAILED'
                    rep['failedNet'] = net
                    rep['failedPin'] = '%s.%s' % (target['pin']['ref'], target['pin']['pin'])
                    rep['failedGoalBlocked'] = bool(grid.blocked[target['node']])
                    rep['failedGoalOwner'] = owner.get(target['node'])
                    rep['failedGoalXY'] = [grid.ij(target['node'])[0] * g, grid.ij(target['node'])[1] * g]
                    rep['doneNets'] = sorted(per_net)
                    _gi, _gj = grid.ij(target['node'])
                    rep['failedGoalNeighborState'] = [
                        {'i': _gi + di, 'j': _gj + dj, 'blocked': bool(grid.blocked[grid.idx(_gi + di, _gj + dj)]),
                         'owner': owner.get(grid.idx(_gi + di, _gj + dj))}
                        for di, dj in DIRS if grid.inb(_gi + di, _gj + dj)]
                    rep['blockedReason'] = 'ROUTE_FAILED: A* exhausted (%d expansions) reaching pin %s.%s of net %s' % (
                        exp, target['pin']['ref'], target['pin']['pin'], net)
                    rep['seconds'] = round(time.time() - t0, 3)
                    rep['expansions'] = used_expansions
                    return None, rep
                # record vertex nodes of this path (endpoints + turns): crossing there is forbidden
                for _k in range(len(path_nodes)):
                    if _k == 0 or _k == len(path_nodes) - 1:
                        vertices.add(path_nodes[_k]); continue
                    _a, _b, _c = path_nodes[_k - 1], path_nodes[_k], path_nodes[_k + 1]
                    if (_b - _a) != (_c - _b):
                        vertices.add(path_nodes[_k])
                for _n in path_nodes:
                    _ow = owner.get(_n)
                    if _ow is not None and _ow != net:
                        rep['crossings'] = rep.get('crossings', 0) + 1
                # build polyline: tree node -> ... -> target node -> connector (reversed, without target node) -> pin
                grid_pts = [(grid.ij(n)[0] * g, grid.ij(n)[1] * g) for n in path_nodes]
                conn_pts = list(target['pts'])     # pin -> ... -> node
                if first_wire:
                    # include the root pin's outgoing connector (pin -> ... -> root node) so the first
                    # wire really starts at its pin (otherwise the root pin would stay unconnected)
                    poly = list(root['pts']) + grid_pts[1:] + list(reversed(conn_pts))[1:]
                    first_wire = False
                else:
                    poly = grid_pts + list(reversed(conn_pts))[1:]
                poly = _merged_polyline(poly)
                # where does it start? start node coord == first connector coord for root, else tree node coord
                wires.append({'net': net, 'pts': _pts_flat(poly),
                              'why': 'autoroute %s: %s.%s -> tree' % (net, target['pin']['ref'], target['pin']['pin']),
                              'batch': None})
                # add path nodes to tree / owner
                for n in path_nodes:
                    tree.add(n)
                    owner[n] = net
                for n in (target['node'],):
                    tree.add(n); owner[n] = net
                # reserve connector segments: block nodes near them for other nets (mark owner for nearby nodes)
                _mark_connector_owner(grid, target['pts'], net, owner, clearance, noncrossable)
                pending.pop(0)
            _mark_connector_owner(grid, root['pts'], net, owner, clearance, noncrossable)
        per_net[net] = {'pins': ['%s.%s' % (p['ref'], p['pin']) for p in pr], 'wires': len(wires) - count_before,
                        'pinsConnected': len(pr)}
        # the first wire above was created per connected pin; for a 2-pin net -> 1 wire.
    if cfg.get('cleanTrees'):
        from .neat import branches
        wires=branches(wires)
        if not wires:
            return None,dict(rep,errorCode='ROUTE_EMPTY')
        for net in per_net:
            per_net[net]['wires']=sum(w['net']==net for w in wires)
    # ---- append wires, assign batches to the block of their starting pin (root pin block)
    refblock = {p['ref']: p.get('block') for p in newp.get('parts') or [] if isinstance(p, dict)}
    blocks = [b.get('id') for b in newp.get('blocks') or [] if isinstance(b, dict) and b.get('id')]
    # choose batch: block of the first point's nearest pin's ref (lookup by coordinate)
    def block_of_pt(x, y):
        for ref, pm in (newp.get('pins') or {}).items():
            for pn, xy in (pm or {}).items():
                if abs(xy[0] - x) < 1e-3 and abs(xy[1] - y) < 1e-3:
                    return refblock.get(ref) or (blocks[0] if blocks else 'ROUTE')
        return blocks[0] if blocks else 'ROUTE'
    start_idx = len(newp.get('wires') or [])
    for w in wires:
        pts = w['pts']
        if not w.get('batch'):
            w['batch'] = block_of_pt(pts[0], pts[1])
    newp['wires'] = wires
    # rebuild batches.route completely: every wire/label/flag must be covered exactly once
    all_wires = newp.get('wires') or []
    all_labels = newp.get('labels') or []
    all_flags = newp.get('flags') or []
    # first ensure each label/flag has a batch in blocks; fallback: first block
    default_block = blocks[0] if blocks else 'ROUTE'
    for l in all_labels:
        if l.get('batch') not in blocks:
            l['batch'] = block_of_pt(*((newp['pins'].get(l['ref']) or {}).get(l['pin']) or (0, 0))) if l.get('ref') in (newp.get('pins') or {}) else default_block
    for f in all_flags:
        if f.get('batch') not in blocks:
            f['batch'] = default_block
    route_names = list(blocks)
    # include any batch names present on items that are not in blocks
    for it in list(all_wires) + list(all_labels) + list(all_flags):
        bn = it.get('batch')
        if bn and bn not in route_names:
            route_names.append(bn)
    broute = []
    for bn in route_names:
        broute.append({'name': bn,
                       'wires': [i for i, w in enumerate(all_wires) if w.get('batch') == bn],
                       'flags': [i for i, f in enumerate(all_flags) if f.get('batch') == bn],
                       'labels': [i for i, l in enumerate(all_labels) if l.get('batch') == bn]})
    newp['batches'] = dict(newp.get('batches') or {})
    newp['batches']['route'] = broute
    # keep place batches as-is (parts unchanged)
    # meta + hash
    newp.setdefault('meta', {})['autoroute'] = {
        'schema': 'autoroute-evidence/1', 'ok': True, 'grid': g, 'clearance': clearance, 'lead': lead,
        'nets': sorted(routed_nets), 'netPinCounts': {n: len(v) for n, v in routed_nets.items()},
        'wiresAdded': len(wires), 'labelsRemoved': n_lab_removed,
        'turnPenalty': turn_penalty, 'expansions': used_expansions,
    }
    newp['meta']['planHash'] = _plan_hash(newp)

    # ---- verification (never return an unsafe plan)
    from . import plancheck, offline
    iss, _st = plancheck.validate_plan(newp)
    ca = _cl.audit(newp, {'minWireClearance': clearance, 'minBodyGap': clearance})
    rep['validateIssues'] = [{'code': i.get('code'), 'path': i.get('path', ''), 'message': str(i.get('message', ''))[:200]} for i in iss[:20]]
    rep['clearanceIssues'] = ca.get('issues', [])[:20]
    rep['wiresAdded'] = len(wires)
    rep['labelsRemoved'] = n_lab_removed
    rep['perNet'] = per_net
    rep['expansions'] = used_expansions
    rep['seconds'] = round(time.time() - t0, 3)
    if iss:
        rep['errorCode'] = 'ROUTE_VALIDATION_FAILED'
        rep['blockedReason'] = 'ROUTE_VALIDATION_FAILED: %s' % sorted(set(i.get('code', '') for i in iss))[:12]
        return None, rep
    if not ca.get('ok'):
        rep['errorCode'] = 'ROUTE_CLEARANCE_FAILED'
        rep['blockedReason'] = 'ROUTE_CLEARANCE_FAILED: %d clearance issue(s): %s' % (len(ca['issues']), ca['issues'][:3])
        return None, rep
    # connectivity simulation must be exact
    try:
        got, diffs, conflicts = offline.simulate(newp)
        rep['simDiffs'] = len(diffs); rep['simConflicts'] = len(conflicts)
        if diffs or conflicts:
            rep['errorCode'] = 'ROUTE_CONNECTIVITY_FAILED'
            rep['blockedReason'] = 'ROUTE_CONNECTIVITY_FAILED: %d diffs, %d conflicts (first: %s)' % (len(diffs), len(conflicts), str((diffs or conflicts)[:2])[:200])
            return None, rep
    except Exception as e:
        rep['errorCode'] = 'ROUTE_VALIDATION_FAILED'
        rep['blockedReason'] = 'simulate crashed: %s' % str(e)[:200]
        return None, rep
    rep['ok'] = True
    rep['status'] = 'ROUTED'
    rep['planHashBefore'] = plan.get('meta', {}).get('planHash')
    rep['planHashAfter'] = newp['meta']['planHash']
    return newp, rep


def _plan_hash(plan):
    from . import plancheck as _pc
    return _pc.plan_hash(plan)


def _mark_connector_owner(grid, pts, net, owner, clearance, noncrossable=None):
    """Reserve grid nodes near a connector polyline for this net (other nets must keep clear)."""
    from . import clearance as _cl
    g = grid.g
    for k in range(len(pts) - 1):
        a, b = (pts[k][0], pts[k][1]), (pts[k + 1][0], pts[k + 1][1])
        ia = max(grid.i0, int(math.floor((min(a[0], b[0]) - clearance) / g)))
        ib = min(grid.i1, int(math.ceil((max(a[0], b[0]) + clearance) / g)))
        ja = max(grid.j0, int(math.floor((min(a[1], b[1]) - clearance) / g)))
        jb = min(grid.j1, int(math.ceil((max(a[1], b[1]) + clearance) / g)))
        for i in range(ia, ib + 1):
            for j in range(ja, jb + 1):
                if _cl._seg_pt_dist(a, b, (i * g, j * g)) <= clearance + 1e-9:
                    nid = grid.idx(i, j)
                    if owner.get(nid) in (None, net):
                        owner[nid] = net
                    if noncrossable is not None:
                        noncrossable.add(nid)
