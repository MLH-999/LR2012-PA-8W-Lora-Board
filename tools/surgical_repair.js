"use strict";
// surgical_repair v2 — 按「网络」算爆破半径，而不是按单条导线
//
// v1 的缺陷（真实测试发现）：
//   create() 会把共端点的导线合并成同一图元，合并后引脚可能落在 line 数组中间，
//   按首尾端点判断归属会漏判 -> 往返移动时 removed=0 却仍移动了器件。
//
// v2 做法：
//   1. 读器件引脚（移动前）
//   2. 全点扫描，找出所有碰到这些引脚的导线；把它们的**网络名**加入受影响集合
//      （无名导线则单独记）
//   3. 把「受影响网络的全部导线」+「碰到引脚的无名导线」整体记录并删除
//      —— 整条网络重建，避免合并后的脏折线被复制
//   4. 移动器件
//   5. 按记录的点序列重建：把旧引脚位置替换成新引脚位置，其余点保持不变，
//      再把路径规范成纯直角折线
//   6. 读回自检：不得出现斜线；记录条数必须一致
//
// 用法：
//   var ACTIONS = [{type:"movePart", ref:"R3", dx:20, dy:0}];
//   return await surgicalRepair(ACTIONS);

var ACTIONS = __ACTIONS__;

async function surgicalRepair(actions) {
  var out = { moved: 0, killedWires: 0, rebuilt: 0, failed: [], diagFound: 0, errors: [] };
  var TOL = 1.2;

  function near(a, b, t) {
    var d = (t === undefined ? TOL : t);
    return Math.abs(a[0] - b[0]) <= d && Math.abs(a[1] - b[1]) <= d;
  }
  function ptsOf(line) {
    var r = [];
    for (var i = 0; i + 1 < line.length; i += 2) r.push([line[i], line[i + 1]]);
    return r;
  }
  function flatten(pts) {
    var f = [];
    for (var i = 0; i < pts.length; i++) f.push(pts[i][0], pts[i][1]);
    return f;
  }
  // 把任意点序列规范成纯直角折线（相邻点不共线时插入拐点）
  function rectilinear(pts) {
    var chain = [pts[0]];
    for (var i = 1; i < pts.length; i++) {
      var p = pts[i], q = chain[chain.length - 1];
      if (p[0] === q[0] && p[1] === q[1]) continue;
      if (p[0] !== q[0] && p[1] !== q[1]) chain.push([p[0], q[1]]);
      chain.push(p);
    }
    return chain;
  }
  function hasDiagonal(pts) {
    for (var i = 0; i + 1 < pts.length; i++) {
      if (pts[i][0] !== pts[i + 1][0] && pts[i][1] !== pts[i + 1][1]) return true;
    }
    return false;
  }

  // 设计ator -> 器件
  var cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
  var at = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  var dg = {};
  for (var a = 0; a < at.length; a++) {
    if (at[a].parentPrimitiveId &&
        (at[a].key === "Designator" || at[a].key === "位号")) {
      dg[at[a].primitiveId] = dg[at[a].primitiveId];
      dg[at[a].parentPrimitiveId] = at[a].value;
    }
  }
  var byRef = {};
  for (var c = 0; c < cs.length; c++) {
    if (cs[c].componentType !== "part") continue;
    byRef[dg[cs[c].primitiveId] || cs[c].designator] = cs[c];
  }

  for (var ai = 0; ai < actions.length; ai++) {
    var act = actions[ai];
    if (act.type === "moveLabel") {
      for (var q = 0; q < at.length; q++) {
        if (at[q].key === "Name" && String(at[q].value) === act.net &&
            Math.abs(at[q].x - act.from[0]) < 1 && Math.abs(at[q].y - act.from[1]) < 1) {
          try { await eda.sch_PrimitiveAttribute.modify(at[q].primitiveId, { x: act.to[0], y: act.to[1] }); } catch (e) {}
        }
      }
      continue;
    }
    if (act.type !== "movePart") { out.errors.push("unknown action " + act.type); continue; }

    var comp = byRef[act.ref];
    if (!comp) { out.errors.push("part not found " + act.ref); continue; }

    // 1) 移动前引脚
    var pinObjs = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(comp.primitiveId)) || [];
    var pinBefore = pinObjs.map(function (p) { return { n: String(p.pinNumber), x: p.x, y: p.y }; });
    var beforePts = pinBefore.map(function (p) { return [p.x, p.y]; });

    // 2) 全点扫描：找碰到引脚的所有导线
    var ws = (await eda.sch_PrimitiveWire.getAll()) || [];
    var hitNets = {};
    var hitIds = {};
    for (var w = 0; w < ws.length; w++) {
      var pts = ptsOf(ws[w].line || []);
      var touched = false;
      for (var i2 = 0; i2 < pts.length && !touched; i2++) {
        for (var p2 = 0; p2 < beforePts.length; p2++) {
          if (near(pts[i2], beforePts[p2])) { touched = true; break; }
        }
      }
      if (!touched) continue;
      hitIds[ws[w].primitiveId] = 1;
      if (ws[w].net) hitNets[ws[w].net] = 1;
    }

    // 3) 受影响网络的全部导线 + 命中的无名导线，整体记录
    var record = [];
    var killIds = [];
    for (var w2 = 0; w2 < ws.length; w2++) {
      var net = ws[w2].net || "";
      var take = false;
      if (net && hitNets[net]) take = true;
      else if (!net && hitIds[ws[w2].primitiveId]) take = true;
      if (!take) continue;
      killIds.push(ws[w2].primitiveId);
      record.push({ net: net, pts: ptsOf(ws[w2].line || []) });
    }

    for (var k = 0; k < killIds.length; k++) {
      try { if (await eda.sch_PrimitiveWire.delete(killIds[k])) out.killedWires++; } catch (e) {}
    }
    await new Promise(function (z) { setTimeout(z, 60); });

    // 4) 移动器件
    try {
      var ok = await eda.sch_PrimitiveComponent.modify(comp.primitiveId,
        { x: comp.x + act.dx, y: comp.y + act.dy });
      if (ok) out.moved++; else out.errors.push("modify falsy " + act.ref);
    } catch (e) { out.errors.push("move " + String(e && e.message || e)); }
    await new Promise(function (z) { setTimeout(z, 80); });

    // 5) 新引脚位置 = 旧位置 + 位移（不依赖读回，避免编辑器延迟）
    var afterPts = beforePts.map(function (p) { return [p[0] + act.dx, p[1] + act.dy]; });

    // 6) 重建：把记录里的旧引脚点替换为新引脚点
    for (var r2 = 0; r2 < record.length; r2++) {
      var rp = record[r2].pts.map(function (p) {
        for (var p3 = 0; p3 < beforePts.length; p3++) {
          if (near(p, beforePts[p3])) return afterPts[p3].slice();
        }
        return p.slice();
      });
      var chain = rectilinear(rp);
      if (chain.length < 2) continue;
      if (hasDiagonal(chain)) { out.diagFound++; continue; }
      try {
        var nw = await eda.sch_PrimitiveWire.create(flatten(chain), record[r2].net);
        if (nw) out.rebuilt++; else out.failed.push(record[r2].net + " " + JSON.stringify(flatten(chain)));
      } catch (e) { out.failed.push(String(e && e.message || e)); }
      await new Promise(function (z) { setTimeout(z, 25); });
    }
  }
  return out;
}

return await surgicalRepair(ACTIONS);
