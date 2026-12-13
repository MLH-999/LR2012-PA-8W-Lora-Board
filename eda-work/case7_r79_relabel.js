// R79: 定向重贴17个迷失引脚（锚点取导线中点，避开引脚特殊标志）
const projectId = '5da3c7180c2b4eb09df36a0045f82e65', schematicName = 'SCH_Handheld_Mainboard';
const pages = {
  P1_CHARGER: '1643c4caa4ecc645',
  P2_POWER: 'c6d0621ca8032a81',
  P3_MODPOWER: '855a05dd6ee8baa9',
  P4_MCU_HMI: 'c55c15acd9947f77',
  P5_MODULES: 'dd91f168753a1550'
};
const a = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const pageName = a.pageName, pageUuid = pages[pageName];
const targets = a.targets || []; // [{des, pin, net}]

const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab || pageUuid, 30000);
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
await new Promise(r => setTimeout(r, 800));
const comps = (await eda.sch_PrimitiveComponent.getAll()) || [];
const wires = ((await eda.sch_PrimitiveWire.getAll()) || []).map(w => ({ id: w.getState_PrimitiveId(), line: (w.getState_Line() || []).map(Math.round) }));
const compMap = new Map();
for (const c of comps) { const d = c.getState_Designator && c.getState_Designator(); if (d) compMap.set(d, c); }

const added = [], failed = [], nowire = [];
for (const t of targets) {
  const comp = compMap.get(t.des);
  if (!comp) { nowire.push({ ...t, why: 'no comp' }); continue; }
  const pins = await comp.getAllPins();
  const arr = Object.values(pins || {});
  const p = arr.find(q => String(q.pinNumber) === String(t.pin));
  if (!p) { nowire.push({ ...t, why: 'no pin' }); continue; }
  const touch = wires.filter(w => {
    const l = w.line; const pts = [];
    for (let i = 0; i + 1 < l.length; i += 2) pts.push([l[i], l[i + 1]]);
    return pts.some(([x, y]) => Math.abs(x - p.x) <= 2 && Math.abs(y - p.y) <= 2);
  });
  if (!touch.length) { nowire.push({ ...t, why: 'no wire', px: p.x, py: p.y }); continue; }
  // 锚点：导线中点（避引脚）
  const l = touch[0].line;
  const mid = [Math.round((l[0] + l[l.length - 2]) / 2), Math.round((l[1] + l[l.length - 1]) / 2)];
  const r = await eda.sch_SourcePrimitiveAttribute.addNetLabel({ projectId, schematicName, pageName, primitiveId: touch[0].id, net: t.net, x: mid[0], y: mid[1] });
  if (r && r.ok === false) { failed.push({ ...t, err: JSON.stringify(r.error).slice(0, 160), wire: l.slice(0, 6) }); continue; }
  added.push(t.net + '@' + t.des + '-' + t.pin);
}
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
return { page: pageName, added, failed, nowire };
