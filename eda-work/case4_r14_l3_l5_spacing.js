const pcbUuid = 'd20fcd23e9f4b231';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('PCB未就绪');
const mm = v => v / 0.0254;
const all = await eda.pcb_PrimitiveComponent.getAll();
const l5 = all.find(c => c.getState_Designator() === 'L5');
if (!l5) throw new Error('缺少L5');
await eda.pcb_PrimitiveComponent.modify(l5.getState_PrimitiveId(), { x: mm(18.75), y: mm(21.24), rotation: 0 });
const saved = await eda.pcb_Document.save();
if (!saved) throw new Error('L5间距修正保存失败');
await new Promise(r => setTimeout(r, 1000));
const c = (await eda.pcb_PrimitiveComponent.getAll()).find(c => c.getState_Designator() === 'L5');
return {
  saved,
  readback: [{
    ref: 'L5', requested: [18.75, 21.24, 0], xMm: c.getState_X() * 0.0254,
    yMm: c.getState_Y() * 0.0254, rotation: c.getState_Rotation(),
    bbox: await eda.pcb_Primitive.getPrimitivesBBox([c.getState_PrimitiveId()])
  }]
};
