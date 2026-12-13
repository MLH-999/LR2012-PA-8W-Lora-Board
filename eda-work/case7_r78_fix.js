// R78: 两阶段修复 —— A:删全部线网标签(旗标保留) B:按引脚锚定重加(同组只加一次)
const projectId = '5da3c7180c2b4eb09df36a0045f82e65', schematicName = 'SCH_Handheld_Mainboard';
const pages = {
  P1_CHARGER: '1643c4caa4ecc645',
  P2_POWER: 'c6d0621ca8032a81',
  P3_MODPOWER: '855a05dd6ee8baa9',
  P4_MCU_HMI: 'c55c15acd9947f77',
  P5_MODULES: 'dd91f168753a1550'
};
const a = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const namedNets = new Set(a.namedNets || []);
const phase = a.phase;

const pageName = a.pageName, pageUuid = pages[pageName];
const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab || pageUuid, 30000);
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
await new Promise(r => setTimeout(r, 800));

const wires = ((await eda.sch_PrimitiveWire.getAll()) || []).map(w => ({ id: w.getState_PrimitiveId(), line: (w.getState_Line() || []).map(v => Math.round(v)) }));
const wireIds = new Set(wires.map(w => w.id));

if (phase === 'A') {
  // 删线网标签（父级是导线的 Name 属性）
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const seen = new Set(); const toDel = [];
  let flagKept = 0;
  for (const at of attrs) {
    const id = at.getState_PrimitiveId();
    if (seen.has(id)) continue; seen.add(id);
    let v = '', k = '', pid = '';
    try { v = at.getState_Value() || ''; } catch (e) {}
    try { k = at.getState_Key() || ''; } catch (e) {}
    try { pid = at.getState_ParentPrimitiveId() || ''; } catch (e) {}
    if (!v || k !== 'Name' || !namedNets.has(v)) continue;
    if (wireIds.has(pid)) toDel.push(id);
    else flagKept++;
  }
  let deleted = 0;
  if (toDel.length) {
    const r = await eda.sch_PrimitiveObject.delete(toDel);
    if (!r) throw new Error('删除线网标签返回false: ' + toDel.length);
    deleted = toDel.length;
    await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
    await new Promise(r2 => setTimeout(r2, 1200));
  }
  return { phase, page: pageName, marked: toDel.length, deleted, flagKept };
}

// phase B: 按引脚锚定重加
const pinTargets = a.pinTargets || []; // [{des, pin, net}]
const comps = (await eda.sch_PrimitiveComponent.getAll()) || [];
const compMap = new Map();
for (const c of comps) { const d = c.getState_Designator && c.getState_Designator(); if (d) compMap.set(d, c); }

// 并查集
const parent = new Map();
const find = x => { let r = x; while (parent.get(r) !== r) r = parent.get(r); parent.set(x, r); return r; };
for (const w of wires) parent.set(w.id, w.id);
const union = (x, y) => { const rx = find(x), ry = find(y); if (rx !== ry) parent.set(rx, ry); };
const wireEnds = wires.map(w => {
  const l = w.line; const pts = [];
  for (let i = 0; i + 1 < l.length; i += 2) pts.push([l[i], l[i + 1]]);
  return { w, pts };
});
// 共享端点的导线并集
for (let i = 0; i < wireEnds.length; i++) {
  for (let j = i + 1; j < wireEnds.length; j++) {
    const A = wireEnds[i], B = wireEnds[j];
    let share = false;
    for (const pa of A.pts) for (const pb of B.pts) if (pa[0] === pb[0] && pa[1] === pb[1]) { share = true; break; }
    if (share) union(A.w.id, B.w.id);
  }
}

const added = [], failed = [], noWire = [], already = [];
const labeledGroups = new Set();
// 组->已命名的named wire?  named wire自身带net
for (const w of wires) { try { if (w.getState_Net) {} } catch (e) {} }
const wireNet = new Map();
{
  const raw = (await eda.sch_PrimitiveWire.getAll()) || [];
  for (const rw of raw) { try { const n = rw.getState_Net && rw.getState_Net(); if (n) wireNet.set(rw.getState_PrimitiveId(), n); } catch (e) {} }
}

for (const t of pinTargets) {
  const comp = compMap.get(t.des);
  if (!comp) { noWire.push({ ...t, why: 'no comp' }); continue; }
  const pins = await comp.getAllPins();
  const arr = Array.isArray(pins) ? pins : Object.values(pins || {});
  const p = arr.find(q => String(q.pinNumber) === String(t.pin));
  if (!p) { noWire.push({ ...t, why: 'no pin' }); continue; }
  // 找端点压该引脚的导线
  const touching = wireEnds.filter(we => we.pts.some(([x, y]) => Math.abs(x - p.x) <= 2 && Math.abs(y - p.y) <= 2));
  if (!touching.length) { noWire.push({ ...t, why: 'no wire at pin', px: p.x, py: p.y }); continue; }
  const root = find(touching[0].w.id);
  // 组已处理过?
  if (labeledGroups.has(root)) { already.push(t.net + '@' + t.des); continue; }
  // 组已带命名线net?
  const gname = (() => { for (const we of wireEnds) if (find(we.w.id) === root) { const n = wireNet.get(we.w.id); if (n) return n; } return null; })();
  if (gname) { labeledGroups.add(root); already.push(t.net + '@' + t.des + ' (group named ' + gname + ')'); continue; }
  // 锚点：导线组上离引脚最近的点
  let best = null;
  for (const we of wireEnds) {
    if (find(we.w.id) !== root) continue;
    const l = we.w.line;
    const pts = [];
    for (let i = 0; i + 1 < l.length; i += 2) pts.push([l[i], l[i + 1]]);
    for (let i = 0; i + 1 < pts.length; i++) {
      const [x1, y1] = pts[i], [x2, y2] = pts[i + 1];
      const dx = x2 - x1, dy = y2 - y1, len2 = dx * dx + dy * dy;
      let tt = len2 ? ((p.x - x1) * dx + (p.y - y1) * dy) / len2 : 0;
      tt = Math.max(0, Math.min(1, tt));
      const cx = Math.round(x1 + tt * dx), cy = Math.round(y1 + tt * dy);
      const d = Math.hypot(p.x - cx, p.y - cy);
      if (!best || d < best.d) best = { d, cx, cy };
    }
  }
  const r = await eda.sch_SourcePrimitiveAttribute.addNetLabel({ projectId, schematicName, pageName, primitiveId: touching[0].w.id, net: t.net, x: best.cx, y: best.cy });
  if (r && r.ok === false) { failed.push({ ...t, err: JSON.stringify(r.error).slice(0, 150) }); continue; }
  labeledGroups.add(root);
  added.push(t.net + '@' + t.des);
}
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 120000 });
return { phase, page: pageName, added: added.length, failed, noWire, already: already.length };
