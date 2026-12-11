const pcbUuid = 'd20fcd23e9f4b231';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('PCB未就绪');
const mm = v => v / 0.0254;
const placement = {
  U3: [9, 22, 270],
  Y2: [9, 27.6, 90],
  Q1: [26, 22.6, 270],
  Q_PA2: [26, 11.5, 270],
  U4: [32, 24, 90],
  J_ANT: [36.5, 24, 90]
};
const all = await eda.pcb_PrimitiveComponent.getAll();
const byRef = Object.fromEntries(all.map(c => [c.getState_Designator(), c]));
for (const ref of Object.keys(placement)) if (!byRef[ref]) throw new Error('缺少器件 '+ref);
for (const [ref, [x,y,rotation]] of Object.entries(placement)) {
  await eda.pcb_PrimitiveComponent.modify(byRef[ref].getState_PrimitiveId(), { x: mm(x), y: mm(y), rotation });
}
const saved = await eda.pcb_Document.save();
if (!saved) throw new Error('关键器件布局保存失败');
await new Promise(r => setTimeout(r, 1200));
const readback = [];
for (const c of await eda.pcb_PrimitiveComponent.getAll()) {
  const ref = c.getState_Designator();
  if (!(ref in placement)) continue;
  const id = c.getState_PrimitiveId();
  const pins = await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(id);
  readback.push({
    ref, id, requested: placement[ref],
    xMm: c.getState_X()*0.0254, yMm: c.getState_Y()*0.0254, rotation: c.getState_Rotation(),
    bboxMm: await eda.pcb_Primitive.getPrimitivesBBox([id]),
    pins: pins.map(p => ({ number: p.getState_PadNumber(), net: p.getState_Net(), xMm: p.getState_X()*0.0254, yMm: p.getState_Y()*0.0254 }))
  });
}
const drcPassed = await eda.pcb_Drc.check(true, false, false);
await eda.pcb_Document.zoomToBoardOutline();
return { saved, readback, drcPassed };
