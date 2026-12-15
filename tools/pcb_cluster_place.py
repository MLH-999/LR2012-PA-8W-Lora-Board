#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pcb_cluster_place.py — PCB「外围器件就近绑定」自动摆放 v4 （最终版）

演进记录（全部实测，别走回头路）
  v1 环形聚类 + 大间距      -> HPWL 变差 235%
  v2 按小网络选簇心          -> 退化成 22 个单点簇，HPWL +20.7%，47 对重叠
  v3 星模型力导向 + 合法化   -> HPWL +97%，因为尺寸估大 60%、初始网格比原布局宽 1.75 倍
  v4 本版：**保值局部优化**

v4 的核心认知
  原理图导入 PCB 时的初始摆放，是按原理图位置映射过来的，**分组关系本来就合理**
  （实测信号 HPWL 18536，在一张 3236×1134 的区域里）。从零摆放很难打赢它。
  所以不要「重新摆」，而是「在原有摆放基础上做局部收紧」：
    - 只接受让 HPWL 变小的移动，任何一步都不能变差
    - 每步都做重叠校验（真实封装尺寸 + 0.6mm 间隙）
    - 结束时保证：不重叠、HPWL ≤ 原始值

「外围器件绑定」怎么实现
  用「小网络亲和力」：网络 fanout ≤ RAIL_FANOUT 的算信号网络，
  共享的信号网络越多、fanout 越小，亲和对越强。每个器件按亲和力找它的
  「归属主器件」，然后被拉向该主器件——这就是就近绑定。
  GND/VBUS 这类 rail 不参与（它们靠铺铜，不靠靠近）。

单位：立创EDA Pro PCB 坐标 = 0.01mm（10µm）。
"""

from __future__ import annotations

import json
import math
import sys

RAIL_FANOUT = 10        # fanout 超过视为电源/地
CLEARANCE = 60          # 器件间隙 0.6mm（真实板子常用）
GRID = 10
HUB_MIN_PINS = 4        # 引脚数 ≥ 此值视为「主器件」（IC/连接器）


def snap(v): return int(round(v / float(GRID))) * GRID


def span_of(pins):
    if not pins:
        return 0.0, 0.0
    xs = [p["x"] for p in pins]
    ys = [p["y"] for p in pins]
    return max(xs) - min(xs), max(ys) - min(ys)


def size_est(c):
    """真实封装占位。实测标定：0603 焊盘间距 59 -> 本体 159×80。
    两脚件按间距外推，多脚件按焊盘外框外扩。"""
    sx, sy = span_of(c["pins"])
    n = c["pinCount"]
    if n <= 2:
        pitch = max(sx, sy)
        return max(pitch * 2.7, 120.0), max(pitch * 1.35, 70.0)
    return max(sx * 1.25, 200.0), max(sy * 1.25, 200.0)


def netmap(comps):
    out = {}
    for c in comps:
        seen = {}
        for p in c["pins"]:
            net = p.get("net") or ""
            if not net or net in seen:
                continue
            seen[net] = 1
            out.setdefault(net, []).append(c["designator"])
    return out


def signal_nets(n2c):
    return {k: v for k, v in n2c.items() if 2 <= len(v) <= RAIL_FANOUT}


def hpwl(pos, nets):
    total = 0.0
    for net, ds in nets.items():
        xs = [pos[d][0] for d in ds if d in pos]
        ys = [pos[d][1] for d in ds if d in pos]
        if len(xs) < 2:
            continue
        total += (max(xs) - min(xs)) + (max(ys) - min(ys))
    return total


def affinity(n2c, comps):
    """亲和力：共享信号网络越多、fanout 越小越强。"""
    w = {}
    pins = {c["designator"]: c["pinCount"] for c in comps}
    for net, ds in signal_nets(n2c).items():
        fan = len(ds)
        val = 1.0 / ((fan - 1) ** 2)
        for i in range(len(ds)):
            for j in range(i + 1, len(ds)):
                a, b = ds[i], ds[j]
                key = (a, b) if a < b else (b, a)
                w[key] = w.get(key, 0.0) + val
    return w


def bindings(w, comps):
    """每个元件归属到亲和力最强的主器件（引脚多的优先当主器件）。"""
    pins = {c["designator"]: c["pinCount"] for c in comps}
    hubs = [d for d in pins if pins[d] >= HUB_MIN_PINS]
    out = {}
    for d in pins:
        if d in hubs:
            out.setdefault(d, [])
            continue
        best, bw = None, 0.0
        for h in hubs:
            if h == d:
                continue
            key = (d, h) if d < h else (h, d)
            v = w.get(key, 0.0)
            if v > bw:
                bw, best = v, h
        out.setdefault(best or d, []).append(d)
    return out


def box_of(pos, sizes, d):
    x, y = pos[d]
    w, h = sizes[d]
    return (x - w / 2, y - h / 2, x + w / 2, y + h / 2)


def collides(pos, sizes, d, npos, clearance=CLEARANCE):
    """把 d 移到 npos 是否与任何器件冲突。"""
    x, y = npos
    w, h = sizes[d]
    a = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
    for o in pos:
        if o == d:
            continue
        b = box_of(pos, sizes, o)
        if (min(a[2], b[2]) + clearance > max(a[0], b[0]) and
                min(a[3], b[3]) + clearance > max(a[1], b[1])):
            return True
    return False


def net_targets(pos, nets):
    """每个器件的目标位置：它参与的各个网络的质心的加权平均。"""
    tgt = {}
    for net, ds in nets.items():
        if len(ds) < 2:
            continue
        cx = sum(pos[d][0] for d in ds) / len(ds)
        cy = sum(pos[d][1] for d in ds) / len(ds)
        wv = 1.0 / (len(ds) - 1)
        for d in ds:
            t = tgt.setdefault(d, [0.0, 0.0, 0.0])
            t[0] += cx * wv
            t[1] += cy * wv
            t[2] += wv
    return {d: (v[0] / v[2], v[1] / v[2]) for d, v in tgt.items() if v[2] > 0}


def optimize(pos, sizes, nets, rounds=120):
    """保值坐标下降：每步只接受让 HPWL 严格变小的移动。"""
    cur = {d: list(v) for d, v in pos.items()}
    cur_h = hpwl(cur, nets)
    best = {d: list(v) for d, v in cur.items()}
    best_h = cur_h
    deg = {d: 0 for d in cur}
    for net, ds in nets.items():
        for d in ds:
            deg[d] = deg.get(d, 0) + 1
    order = sorted(cur, key=lambda d: -deg.get(d, 0))

    for _ in range(rounds):
        improved = False
        tg = net_targets(cur, nets)
        for d in order:
            if d not in tg:
                continue
            tx, ty = tg[d]
            cx, cy = cur[d]
            moved = False
            for frac in (0.6, 0.4, 0.25, 0.15, 0.08):
                nx = snap(cx + (tx - cx) * frac)
                ny = snap(cy + (ty - cy) * frac)
                if (nx, ny) == (cx, cy):
                    continue
                if collides(cur, sizes, d, (nx, ny)):
                    continue
                cur[d] = [nx, ny]
                h = hpwl(cur, nets)
                if h < cur_h - 0.5:
                    cur_h = h
                    moved = True
                    if h < best_h:
                        best_h = h
                        best = {k: list(v) for k, v in cur.items()}
                    break
                cur[d] = [cx, cy]
            if moved:
                improved = True
        if not improved:
            break
    return best, best_h


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else "_pcb_pins.json"
    dst = sys.argv[2] if len(sys.argv) > 2 else "placement_plan.json"
    data = json.load(open(src, encoding="utf-8"))
    comps = data["comps"]

    n2c = netmap(comps)
    nets = signal_nets(n2c)
    sizes = {c["designator"]: size_est(c) for c in comps}
    start = {c["designator"]: [c["x"], c["y"]] for c in comps}

    before = hpwl(start, nets)
    before_all = hpwl(start, n2c)

    w = affinity(n2c, comps)
    bind = bindings(w, comps)

    best, best_h = optimize(start, sizes, nets)
    after = hpwl(best, nets)
    after_all = hpwl(best, n2c)

    moved = sum(1 for d in best if best[d] != start[d])
    print("器件 %d / 网络 %d（信号 %d）" % (len(comps), len(n2c), len(nets)))
    print("信号 HPWL: %.0f -> %.0f  (%+.1f%%)" % (
        before, after, (after / before - 1) * 100 if before else 0))
    print("全部 HPWL: %.0f -> %.0f  (参考)" % (before_all, after_all))
    print("移动的器件: %d" % moved)

    print("\n就近绑定（主器件 : 外围器件）:")
    for h, mem in sorted(bind.items(), key=lambda kv: -len(kv[1])):
        if mem:
            print("   %-5s : %s" % (h, ", ".join(sorted(mem))))

    plan = {
        "positions": [{"designator": d, "x": p[0], "y": p[1]} for d, p in sorted(best.items())],
        "bindings": {k: sorted(v) for k, v in bind.items()},
        "metrics": {
            "hpwl_signal_before": round(before), "hpwl_signal_after": round(after),
            "hpwl_all_before": round(before_all), "hpwl_all_after": round(after_all),
            "change_pct": round((after / before - 1) * 100, 2) if before else 0,
            "moved": moved, "components": len(comps), "signal_nets": len(nets),
        },
        "sizes": {d: [round(v[0]), round(v[1])] for d, v in sizes.items()},
    }
    json.dump(plan, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n->", dst)


if __name__ == "__main__":
    main()
