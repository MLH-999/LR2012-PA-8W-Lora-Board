const pcbUuid = 'd20fcd23e9f4b231';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('PCB未就绪');
const mm = v => v / 0.0254;
const all = await eda.pcb_PrimitiveComponent.getAll();
const l3 = all.find(c => c.getState_Designator() === 'L3');
if (!l3) throw new Error('缺少L3');
await eda.pcb_PrimitiveComponent.modify(l3.getState_PrimitiveId(), { x: mm(16.60), y: mm(21.24), rotation: 0 });
const saved = await eda.pcb_Document.save();
if (!saved) throw new Error('L3间距修正保存失败');
await new Promise(r => setTimeout(r, 1000));
const c = (await eda.pcb_PrimitiveComponent.getAll()).find(c => c.getState_Designator() === 'L3');
return {
  saved,
  readback: [{
    ref: 'L3', requested: [16.60, 21.24, 0], xMm: c.getState_X() * 0.0254,
    yMm: c.getState_Y() * 0.0254, rotation: c.getState_Rotation(),
    bbox: await eda.pcb_Primitive.getPrimitivesBBox([c.getState_PrimitiveId()])
  }]
};
