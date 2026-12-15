#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""region_frames.py — 立创EDA 原理图「用折线分区」工具

给任何 AI / 脚本使用：把原理图按功能块用折线（polyline）框成若干区域，
并在每个框内左下角放该区域标题。

设计原则（这三条是踩坑得来的，别改）
--------------------------------------------------
1. **区域必须先规划、后摆放**。折线框是内容的外接矩形，所以「块内有多少
   器件、多少标签」决定了框有多大。若先随手摆满整页再想框，块与块必然互相
   穿插，框也必然重叠 —— 这就是失败做法。
2. **框只画，不参与电气**。画框不移动任何器件、不改任何导线。因此必须在
   布线完成、DRC 通过之后再画，且重画时只删除 `sch_PrimitivePolygon`。
3. **所有坐标落在 10 单位栅格**。原理图 1 单位 = 10 mil；不落网格会被 DRC
   报 NETOBJECTONGRID。

坐标输入
--------------------------------------------------
需要每块内容的**外接矩形**（EDA 坐标，左下原点）。可以由上层布局脚本给出，
也可以从已有图面量出来。示例：

    blocks = [
        {"id": "BLK1", "title": "一、Type-C 输入 5V",
         "content": [x0, y0, x1, y1]},
        ...
    ]

输出
--------------------------------------------------
`plan()` 返回
    {"frames": [{"id", "poly"}], "titles": [{"x", "y", "text"}]}

`emit_js()` 生成一段可直接 `lceda-pro invoke --code-file` 的 JS，用来落图。

用法
--------------------------------------------------
    python region_frames.py            # 用下面的 SAMPLE 跑一遍，打印结果
"""

from __future__ import annotations

import json
import re

GRID = 10
PAD = 20            # 内容到框的留白
TITLE_BAND = 20     # 框内顶部留给标题的高度
GAP_IN_FRAME = 12   # 折线在左边留的小缺口（视觉上像手工画的框）

CJK = re.compile(u"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]")


def snap(v: float) -> int:
    """对齐到 10 单位栅格。"""
    return int(round(v / float(GRID))) * GRID


def text_width(s: str, font: float = 15.0) -> float:
    """粗估 Arial + 中文混排宽度，用于确保标题放得进框。"""
    w = 0.0
    for ch in s:
        w += font * 1.0 if CJK.match(ch) else font * 0.56
    return w


def plan(blocks, page=(40, 1110), pad=PAD, title_band=TITLE_BAND,
         gutter=20, row_gap=20):
    """把若干块排成「纱窗式」平铺，并给出每块的折线框与标题位置。

    参数
    ----
    blocks : list[dict]  每项含 id / title / content=[x0,y0,x1,y1]
    page   : (x_min, x_max) 可用横向范围
    """
    items = []
    for b in blocks:
        x0, y0, x1, y1 = b["content"]
        w = x1 - x0
        h = y1 - y0
        fw = snap(w + 2 * pad)
        # 标题比内容宽时，框要撑到能放下标题
        tw = text_width(b["title"])
        if fw < tw + 2 * pad:
            fw = snap(tw + 2 * pad)
        fh = snap(h + 2 * pad + title_band)
        items.append({"b": b, "fw": fw, "fh": fh, "w": w, "h": h,
                      "ox": snap(x0), "oy": snap(y0)})

    # 行高优先：高的块先放，减少行数
    order = sorted(items, key=lambda t: -t["fh"])
    rows, cur, curw = [], [], 0
    for it in order:
        need = it["fw"] + (gutter if cur else 0)
        if cur and curw + need > (page[1] - page[0]):
            rows.append(cur)
            cur, curw = [], 0
            need = it["fw"]
        cur.append(it)
        curw += need
    if cur:
        rows.append(cur)

    frames, titles = [], []
    ytop = None
    for row in rows:
        row_h = max(it["fh"] for it in row)
        if ytop is None:
            ytop = 0                      # 上层决定起始高度
            raise ValueError("plan() 需要显式 y_top；见 plan_at_top()")
        x = page[0]
        for it in row:
            place(it, x, ytop, row_h, frames, titles, pad, title_band)
            x += it["fw"] + gutter
        ytop -= row_h + row_gap
    return {"frames": frames, "titles": titles}


def plan_at_top(blocks, y_top, page=(40, 1110), pad=PAD,
                title_band=TITLE_BAND, gutter=20, row_gap=20):
    """同 plan()，但从指定的顶边 y_top 向下排。"""
    items = []
    for b in blocks:
        x0, y0, x1, y1 = b["content"]
        fw = snap((x1 - x0) + 2 * pad)
        tw = text_width(b["title"])
        if fw < tw + 2 * pad:
            fw = snap(tw + 2 * pad)
        fh = snap((y1 - y0) + 2 * pad + title_band)
        items.append({"b": b, "fw": fw, "fh": fh})

    order = sorted(items, key=lambda t: -t["fh"])
    rows, cur, curw = [], [], 0
    for it in order:
        need = it["fw"] + (gutter if cur else 0)
        if cur and curw + need > (page[1] - page[0]):
            rows.append(cur)
            cur, curw = [], 0
            need = it["fw"]
        cur.append(it)
        curw += need
    if cur:
        rows.append(cur)

    frames, titles = [], []
    y = y_top
    for row in rows:
        row_h = max(it["fh"] for it in row)
        x = page[0]
        for it in row:
            fx0, fy1 = snap(x), snap(y)
            fx1, fy0 = fx0 + it["fw"], fy1 - it["fh"]
            frames.append({
                "id": it["b"]["id"],
                "poly": [fx0, fy0, fx1, fy0, fx1, fy1, fx0, fy1, fx0, fy0 + GAP_IN_FRAME],
            })
            titles.append({"x": fx0 + 16, "y": fy0 + 8, "text": it["b"]["title"]})
            x += it["fw"] + gutter
        y -= row_h + row_gap
    return {"frames": frames, "titles": titles}


def check(result):
    """自检：框不得重叠、标题不得溢出框。"""
    bad = []
    fr = result["frames"]
    for i in range(len(fr)):
        a = fr[i]["poly"]
        ax0, ay0, ax1, ay1 = min(a[0::2]), min(a[1::2]), max(a[0::2]), max(a[1::2])
        for j in range(i + 1, len(fr)):
            c = fr[j]["poly"]
            cx0, cy0, cx1, cy1 = min(c[0::2]), min(c[1::2]), max(c[0::2]), max(c[1::2])
            if min(ax1, cx1) > max(ax0, cx0) and min(ay1, cy1) > max(ay0, cy0):
                bad.append("frame overlap: %s <-> %s" % (fr[i]["id"], fr[j]["id"]))
    for t, f in zip(result["titles"], fr):
        a = f["poly"]
        x0 = min(a[0::2])
        x1 = max(a[0::2])
        if t["x"] + text_width(t["text"]) > x1:
            bad.append("title overflows frame: %s" % t["text"])
        if x0 > t["x"]:
            bad.append("title outside frame: %s" % t["text"])
    return bad


DRAW_JS = r'''
"use strict";
// Draw region frames (polylines) + titles. Deletes only existing polygons, so it
// never disturbs parts, wires or net labels.
var FRAMES = __FRAMES__;
var TITLES = __TITLES__;
var out = { removedOld: 0, frames: 0, titles: 0, errors: [] };

try {
  var pl = (await eda.sch_PrimitivePolygon.getAll()) || [];
  var ids = pl.map(function (p) { return p.primitiveId; });
  if (ids.length) { await eda.sch_PrimitivePolygon.delete(ids); out.removedOld = ids.length; }
} catch (e) { out.errors.push("clear:" + String(e && e.message || e)); }

for (var i = 0; i < FRAMES.length; i++) {
  try {
    var r = await eda.sch_PrimitivePolygon.create(FRAMES[i].poly, null, null, 1, null);
    if (r) out.frames++;
    else out.errors.push("poly undefined");
  } catch (e) { out.errors.push(String(e && e.message || e)); }
  await new Promise(function (z) { setTimeout(z, 25); });
}

// titles: replace our own block titles (CJK free text at the frame origin)
try {
  var tl = (await eda.sch_PrimitiveText.getAll()) || [];
  var mine = {};
  for (var t = 0; t < TITLES.length; t++) mine[TITLES[t].text] = 1;
  var kill = [];
  for (var k = 0; k < tl.length; k++) {
    if (mine[String(tl[k].content || "")]) kill.push(tl[k].primitiveId);
  }
  if (kill.length) await eda.sch_PrimitiveText.delete(kill);
} catch (e) { out.errors.push("txtclear:" + String(e && e.message || e)); }

for (var t2 = 0; t2 < TITLES.length; t2++) {
  try {
    var rt = await eda.sch_PrimitiveText.create(TITLES[t2].x, TITLES[t2].y, TITLES[t2].text,
                                                0, null, null, 15, false, false, false);
    if (rt) out.titles++;
  } catch (e) { out.errors.push(String(e && e.message || e)); }
  await new Promise(function (z) { setTimeout(z, 25); });
}
return out;
'''


def emit_js(result, path="draw_frames.js"):
    """生成可直接执行的 JS 文件。"""
    js = (DRAW_JS
          .replace("__FRAMES__", json.dumps(result["frames"], ensure_ascii=False))
          .replace("__TITLES__", json.dumps(result["titles"], ensure_ascii=False)))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(js)
    return path


SAMPLE = [
    {"id": "BLK1", "title": "一、Type-C 输入 5V", "content": [48, 553, 380, 795]},
    {"id": "BLK2", "title": "二、锂电池充电 TP4056", "content": [456, 573, 780, 810]},
    {"id": "BLK3", "title": "三、电池接口", "content": [88, 408, 180, 505]},
    {"id": "BLK4", "title": "四、电源开关", "content": [360, 386, 430, 480]},
    {"id": "BLK5", "title": "五、CMOS 555 振荡", "content": [456, 338, 850, 650]},
    {"id": "BLK6", "title": "六、RC 整形与 LED 驱动", "content": [841, 376, 1130, 625]},
    {"id": "BLK7", "title": "七、充电 / 充满指示", "content": [812, 546, 1000, 795]},
]


if __name__ == "__main__":
    res = plan_at_top(SAMPLE, y_top=810)
    for f, t in zip(res["frames"], res["titles"]):
        a = f["poly"]
        print("%-5s frame=[%4d,%4d,%4d,%4d]  title=%s" % (
            f["id"], min(a[0::2]), min(a[1::2]), max(a[0::2]), max(a[1::2]), t["text"]))
    problems = check(res)
    print("\nproblems:", problems if problems else "none")
    p = emit_js(res)
    print("wrote", p)
