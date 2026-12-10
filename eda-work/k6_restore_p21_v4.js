try { await eda.dmt_EditorControl.openDocument('87d3349289e30d13'); } catch (e) {}
try { await eda.dmt_EditorControl.waitForDocumentReady('87d3349289e30d13', 30000); } catch (e) {}
await new Promise(r => setTimeout(r, 1200));
const out = { changes: [] };
out.removed = await eda.sch_PrimitiveWire.delete(['5bd88c5d3288cb2d']);
await new Promise(r => setTimeout(r, 800));
const add = async (line, note) => {
  try { const w = await eda.sch_PrimitiveWire.create(line); out.changes.push({ note, line, primitiveId: w && w.primitiveId, net: w && w.net }); }
  catch (e) { out.changes.push({ note, line, error: String(e && e.message || e) }); }
};
// VR_PA 绕过 C11-2：L6-2 到既有 VR_PA 旗标。
await add([370, 770, 380, 770], 'VR_PA L6-2');
await add([380, 770, 380, 780], 'VR_PA bypass');
await add([380, 780, 370, 780], 'VR_PA flag');
// C11-2 回到 v4 的 RFO/L6-1/L2-1 节点。
await add([370, 775, 390, 775], 'C11-2');
await add([390, 775, 390, 720], 'C11 to RFO');
await add([390, 720, 370, 720], 'C11 join RFO');
// 按 v4 网表恢复 R3 两端、R1/R2 与 U4 CTRL 同网。
await add([980, 560, 980, 580], 'R3-1');
await add([980, 580, 1020, 580], 'R3 v4 link');
await add([1020, 580, 1020, 560], 'R3-2');
await new Promise(r => setTimeout(r, 2000));
out.consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
out.erc = await eda.sch_Drc.check(false, false, true);
out.save = await eda.sch_Document.save();
return out;
