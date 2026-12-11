const pcbUuid = 'd20fcd23e9f4b231';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('PCB未就绪');
const mm = v => v / 0.0254;
const all = await eda.pcb_PrimitiveComponent.getAll();
const c40 = all.find(c => c.getState_Designator() === 'C40');
if (!c40) throw new Error('缺少C40');
await eda.pcb_PrimitiveComponent.modify(c40.getState_PrimitiveId(), { x: mm(20.80), y: mm(21.24), rotation: 180 });
const saved = await eda.pcb_Document.save();
if (!saved) throw new Error('C40间距修正保存失败');
await new Promise(r => setTimeout(r, 1000));
const c = (await eda.pcb_PrimitiveComponent.getAll()).find(c => c.getState_Designator() === 'C40');
return {
  saved,
  readback: [{
    ref: 'C40', requested: [20.80, 21.24, 180], xMm: c.getState_X() * 0.0254,
    yMm: c.getState_Y() * 0.0254, rotation: c.getState_Rotation(),
    bbox: await eda.pcb_Primitive.getPrimitivesBBox([c.getState_PrimitiveId()])
  }]
};
