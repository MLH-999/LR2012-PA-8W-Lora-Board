const out = { p21: [], p22Removed: null, p22: [] };
const openPage = async uuid => {
  try { await eda.dmt_EditorControl.openDocument(uuid); } catch (e) {}
  try { await eda.dmt_EditorControl.waitForDocumentReady(uuid, 30000); } catch (e) {}
  await new Promise(r => setTimeout(r, 1500));
};
const add = async (bucket, line, net) => {
  try {
    const w = await eda.sch_PrimitiveWire.create(line, net);
    bucket.push({ line, net: net || undefined, primitiveId: w && w.primitiveId, actualNet: w && w.net });
  } catch (e) { bucket.push({ line, net: net || undefined, error: String(e && e.message || e) }); }
};
// P21：仅把既有 L5/C10/L14/PA_IN 各组并在同一节点；L14 上端保持不动。
await openPage('87d3349289e30d13');
await add(out.p21, [675, 720, 685, 720]);
await add(out.p21, [685, 720, 720, 720]);
await add(out.p21, [720, 720, 730, 720]);
// P22：删除三条错误组，保留全部器件及其余走线。
await openPage('8176075c0e165cd6');
try { out.p22Removed = await eda.sch_PrimitiveWire.delete(['aa63d2cf673b2808', '0f58922875b498d4', 'fb46f415892a6eb3']); }
catch (e) { out.p22Removed = String(e && e.message || e); }
await new Promise(r => setTimeout(r, 800));
// 输入匹配节点：33pF 后、15pF 对地、7.5nH 前。
await add(out.p22, [410, 640, 500, 640]);
await add(out.p22, [500, 640, 500, 690]);
await add(out.p22, [500, 640, 570, 640]);
// 7.5nH 后、51R 前与 2.2K/4.3K 分压中点。
await add(out.p22, [610, 640, 700, 640]);
await add(out.p22, [700, 640, 740, 640]);
await add(out.p22, [700, 560, 700, 640]);
await add(out.p22, [700, 640, 700, 710]);
// DIO7 经 10K 到 8050 基极，基极并 100K 对地。
await add(out.p22, [200, 380, 330, 380]);
await add(out.p22, [330, 380, 330, 400]);
await add(out.p22, [330, 400, 390, 400]);
await add(out.p22, [330, 400, 330, 440]);
await add(out.p22, [330, 440, 300, 440]);
// 8050 发射极只接地；集电极绕开发射极，接 2301P 栅极。
await add(out.p22, [410, 380, 410, 350]);
await add(out.p22, [410, 420, 430, 420]);
await add(out.p22, [430, 420, 430, 330]);
await add(out.p22, [430, 330, 460, 330]);
await add(out.p22, [460, 330, 460, 400]);
// 2301P 栅极 100K 对地、源栅 10K 上拉。
await add(out.p22, [460, 330, 540, 330]);
await add(out.p22, [540, 330, 610, 330]);
await add(out.p22, [610, 330, 610, 310]);
await add(out.p22, [610, 310, 630, 310]);
await add(out.p22, [540, 290, 540, 330]);
// P3V3 到 2301P 源极及源栅上拉。
await add(out.p22, [490, 210, 560, 210]);
await add(out.p22, [490, 210, 490, 250]);
await add(out.p22, [490, 250, 490, 380]);
await add(out.p22, [490, 250, 540, 250]);
await add(out.p22, [540, 250, 540, 290]);
// 2301P 漏极独立为 PA_EN，只接偏置上端 2.2K。
await add(out.p22, [490, 420, 490, 500], 'PA_EN');
await add(out.p22, [490, 500, 700, 500]);
await add(out.p22, [700, 500, 700, 520]);
// 3V6 馈电与 100pF/10uF/1nF 去耦，独立于 PA_EN。
await add(out.p22, [640, 460, 700, 460]);
await add(out.p22, [700, 460, 760, 460]);
await add(out.p22, [760, 460, 820, 460]);
await add(out.p22, [820, 460, 820, 480]);
await add(out.p22, [820, 460, 860, 460]);
// PA 漏极、10nH 馈电、漏极 NC、3.3nH 输入。
await add(out.p22, [880, 585, 880, 540]);
await add(out.p22, [820, 540, 880, 540]);
await add(out.p22, [880, 540, 940, 540]);
await add(out.p22, [940, 540, 960, 540]);
await add(out.p22, [820, 520, 820, 540]);
// 200pF 后、24pF 对地与 PA_OUT 跨页旗标。
await add(out.p22, [1110, 540, 1140, 540]);
await add(out.p22, [1140, 540, 1140, 630]);
await add(out.p22, [1140, 540, 1150, 540]);
await new Promise(r => setTimeout(r, 2000));
try { out.consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (e) { out.consistentError = String(e && e.message || e); }
try { out.erc = await eda.sch_Drc.check(false, false, true); } catch (e) { out.ercError = String(e && e.message || e); }
try { out.save = await eda.sch_Document.save(); } catch (e) { out.saveError = String(e && e.message || e); }
return out;
