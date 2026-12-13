// R76: 重放网络标签（addNetLabel，锚点必须压线）
const a = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const targets = a.targets || [];
const pageUuid = a.pageUuid;
const pageName = a.pageName;
const projectId = '5da3c7180c2b4eb09df36a0045f82e65', schematicName = 'SCH_Handheld_Mainboard';

const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab || pageUuid, 30000);
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
await new Promise(r => setTimeout(r, 800));
const wires = ((await eda.sch_PrimitiveWire.getAll()) || []).map(w => ({ id: w.getState_PrimitiveId(), line: w.getState_Line() || [] }));

// 点线段最近距离与垂足
function nearestOnWire(px, py, line) {
  const pts = [];
  for (let i = 0; i + 1 < line.length; i += 2) pts.push([line[i], line[i + 1]]);
  let best = null;
  for (let i = 0; i + 1 < pts.length; i++) {
    const [x1, y1] = pts[i], [x2, y2] = pts[i + 1];
    const dx = x2 - x1, dy = y2 - y1;
    const len2 = dx * dx + dy * dy;
    let t = len2 ? ((px - x1) * dx + (py - y1) * dy) / len2 : 0;
    t = Math.max(0, Math.min(1, t));
    const cx = x1 + t * dx, cy = y1 + t * dy;
    const d = Math.hypot(px - cx, py - cy);
    if (!best || d < best.d) best = { d, cx, cy };
  }
  return best;
}

const MAXD = 80;
const added = [], skipped = [], failed = [];
for (const t of targets) {
  let bw = null;
  for (const w of wires) {
    const r = nearestOnWire(t.x, t.y, w.line);
    if (r && (!bw || r.d < bw.d)) bw = { w, d: r.d, cx: r.cx, cy: r.cy };
  }
  if (!bw || bw.d > MAXD) { skipped.push({ net: t.net, x: t.x, y: t.y, d: bw ? +bw.d.toFixed(1) : null }); continue; }
  // 锚点取整到线端/中点无所谓，压线即可
  const ax = Math.round(bw.cx), ay = Math.round(bw.cy);
  const r = await eda.sch_SourcePrimitiveAttribute.addNetLabel({ projectId, schematicName, pageName, primitiveId: bw.w.id, net: t.net, x: ax, y: ay });
  if (r && r.ok === false) { failed.push({ net: t.net, err: JSON.stringify(r.error).slice(0, 120) }); continue; }
  added.push(t.net);
}
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 120000 });
return { page: pageName, added: added.length, skipped, failed: failed.slice(0, 10), failCount: failed.length };
