const pcbUuid = 'd20fcd23e9f4b231';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('PCB未就绪');
const mm = v => v / 0.0254;
const placement = {
  U3: [8.70, 22.0, 270],
  L20: [23.30, 21.24, 0],
  Q1: [27.25, 22.6, 270],
  L22: [30.35, 21.24, 0],
  C48: [32.25, 21.24, 0]
};
const all = await eda.pcb_PrimitiveComponent.getAll();
const byRef = Object.fromEntries(all.map(c => [c.getState_Designator(), c]));
for (const [ref, [x, y, rotation]] of Object.entries(placement)) {
  if (!byRef[ref]) throw new Error('缺少器件 ' + ref);
  await eda.pcb_PrimitiveComponent.modify(byRef[ref].getState_PrimitiveId(), { x: mm(x), y: mm(y), rotation });
}
const saved = await eda.pcb_Document.save();
if (!saved) throw new Error('成组间距修正保存失败');
await new Promise(r => setTimeout(r, 1000));
const readback = [];
for (const c of await eda.pcb_PrimitiveComponent.getAll()) {
  const ref = c.getState_Designator();
  if (!(ref in placement)) continue;
  readback.push({
    ref, requested: placement[ref], xMm: c.getState_X() * 0.0254, yMm: c.getState_Y() * 0.0254,
    rotation: c.getState_Rotation(), bbox: await eda.pcb_Primitive.getPrimitivesBBox([c.getState_PrimitiveId()])
  });
}
return { saved, readback };
