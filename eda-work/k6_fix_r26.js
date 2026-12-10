try { await eda.dmt_EditorControl.openDocument('8176075c0e165cd6'); } catch (e) {}
try { await eda.dmt_EditorControl.waitForDocumentReady('8176075c0e165cd6', 30000); } catch (e) {}
await new Promise(r => setTimeout(r, 1200));
const out = { gate: [], supply: [] };
out.removed = await eda.sch_PrimitiveWire.delete(['d4f53141319715db', 'eafbcff5f509ecf9']);
await new Promise(r => setTimeout(r, 800));
const add = async (bucket, line) => {
  try { const w = await eda.sch_PrimitiveWire.create(line); bucket.push({ line, primitiveId: w && w.primitiveId, net: w && w.net }); }
  catch (e) { bucket.push({ line, error: String(e && e.message || e) }); }
};
// 2301P 栅极：8050 集电极、100K 下拉、源栅 10K 的栅极端。
await add(out.gate, [410, 420, 430, 420]);
await add(out.gate, [430, 420, 430, 330]);
await add(out.gate, [430, 330, 460, 330]);
await add(out.gate, [460, 330, 460, 400]);
await add(out.gate, [460, 330, 540, 330]);
await add(out.gate, [540, 330, 610, 330]);
await add(out.gate, [610, 330, 610, 310]);
await add(out.gate, [610, 310, 630, 310]);
await add(out.gate, [540, 290, 540, 330]);
// P3V3：只到 2301P 源极和 R26 上端，不跨接 R26 两端。
await add(out.supply, [490, 210, 560, 210]);
await add(out.supply, [490, 210, 490, 250]);
await add(out.supply, [490, 250, 490, 380]);
await add(out.supply, [490, 250, 540, 250]);
await new Promise(r => setTimeout(r, 2000));
out.consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
out.erc = await eda.sch_Drc.check(false, false, true);
out.save = await eda.sch_Document.save();
return out;
