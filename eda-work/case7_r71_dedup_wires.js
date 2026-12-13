// R71: 删除P2完全重叠的复制导线（保留一份）
const page = 'c6d0621ca8032a81'; // P2_POWER
const tab = await eda.dmt_EditorControl.openDocument(page);
await eda.dmt_EditorControl.waitForDocumentReady(tab || page, 30000);
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
await new Promise(r => setTimeout(r, 800));
const wires = (await eda.sch_PrimitiveWire.getAll()) || [];
// 按几何分组（同一线内自重叠不算）
const groups = new Map();
for (const w of wires) {
  const l = w.getState_Line() || [];
  const pts = [];
  for (let i = 0; i + 1 < l.length; i += 2) pts.push([Math.round(l[i]), Math.round(l[i + 1])]);
  // 规范化：正反同几何归一
  const fwd = JSON.stringify(pts);
  const rev = JSON.stringify(pts.slice().reverse());
  const key = fwd < rev ? fwd : rev;
  if (!groups.has(key)) groups.set(key, []);
  groups.get(key).push(w.getState_PrimitiveId());
}
const toDelete = [];
let kept = 0;
for (const ids of groups.values()) {
  ids.sort();
  kept++;
  for (let i = 1; i < ids.length; i++) toDelete.push(ids[i]);
}
if (!toDelete.length) return { deleted: 0, kept: groups.size, note: '无重叠' };
const del = await eda.sch_PrimitiveWire.delete(toDelete);
if (!del) throw new Error('delete返回false: ' + toDelete.length + '根');
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
await new Promise(r => setTimeout(r, 800));
const remain = ((await eda.sch_PrimitiveWire.getAll()) || []).length;
return { deleted: toDelete.length, keptWires: kept, remain, before: wires.length };
