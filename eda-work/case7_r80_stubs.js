// R80: 电容链桩线重建 —— 删除互压桩线，按引脚方向重放8mil隔离命名桩
const projectId = '5da3c7180c2b4eb09df36a0045f82e65', schematicName = 'SCH_Handheld_Mainboard';
const pages = {
  P2_POWER: 'c6d0621ca8032a81',
  P4_MCU_HMI: 'c55c15acd9947f77',
  P5_MODULES: 'dd91f168753a1550'
};
const a = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const pageName = a.pageName, pageUuid = pages[pageName];
// targets: [{des, pin, net}]
const targets = a.targets || [];

const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab || pageUuid, 30000);
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
await new Promise(r => setTimeout(r, 800));
const comps = (await eda.sch_PrimitiveComponent.getAll()) || [];
const wires = ((await eda.sch_PrimitiveWire.getAll()) || []).map(w => ({ id: w.getState_PrimitiveId(), line: (w.getState_Line() || []).map(Math.round) }));
const compMap = new Map();
for (const c of comps) { const d = c.getState_Designator && c.getState_Designator(); if (d) compMap.set(d, c); }

const done = [], failed = [], nowire = [];
for (const t of targets) {
  const comp = compMap.get(t.des);
  if (!comp) { nowire.push({ ...t, why: 'no comp' }); continue; }
  const pins = await comp.getAllPins();
  const arr = Object.values(pins || {});
  const p = arr.find(q => String(q.pinNumber) === String(t.pin));
  if (!p) { nowire.push({ ...t, why: 'no pin' }); continue; }
  // 找压该引脚的所有导线（≤10mil）并删除
  const touch = wires.filter(w => {
    const l = w.line; const pts = [];
    for (let i = 0; i + 1 < l.length; i += 2) pts.push([l[i], l[i + 1]]);
    return pts.some(([x, y]) => Math.abs(x - p.x) <= 3 && Math.abs(y - p.y) <= 3);
  });
  if (touch.length) {
    const del = await eda.sch_PrimitiveWire.delete(touch.map(w => w.id));
    if (!del) { failed.push({ ...t, err: 'delete false', n: touch.length }); continue; }
    await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
    await new Promise(r => setTimeout(r, 600));
  }
  // 方向：垂直于被删桩，且指向背离另一引脚的一侧（彻底杜绝互压）
  let dx = 0, dy = -15;
  if (touch.length) {
    const l = touch[0].line;
    const sx = l[2] - l[0], sy = l[3] - l[1];
    const len = Math.hypot(sx, sy) || 1;
    // 垂直方向
    let px = -sy / len, py = sx / len;
    // 另一引脚位置
    const q = arr.find(r2 => String(r2.pinNumber) !== String(t.pin));
    if (q) {
      const ox = q.x - p.x, oy = q.y - p.y;
      if (px * ox + py * oy > 0) { px = -px; py = -py; }
    }
    dx = Math.round(px * 15); dy = Math.round(py * 15);
  }
  const r = await eda.sch_SourcePrimitiveWire.add({ projectId, schematicName, pageName, line: [[p.x, p.y], [p.x + dx, p.y + dy]], net: t.net });
  if (r && r.ok === false) { failed.push({ ...t, err: JSON.stringify(r.error).slice(0, 140) }); continue; }
  done.push(t.net + '@' + t.des + '-' + t.pin);
}
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
return { page: pageName, done, failed, nowire };
