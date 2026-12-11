const pcbUuid = 'd20fcd23e9f4b231';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('PCB未就绪');
const mm = v => v / 0.0254;
const placement = {
  L2:[12.4,21.24,0], C2:[14.4,21.24,0], L3:[16.4,21.24,0], L5:[18.4,21.24,0],
  C40:[20.4,21.24,180], L20:[22.4,21.24,0], L22:[29.0,21.24,0], C48:[31.1,21.24,0],
  C22:[14.6,23.3,270], C9:[16.4,23.3,270], C41:[20.4,23.3,90], C42:[22.4,23.3,90],
  C4:[16.4,19.2,0], L14:[18.4,19.2,90], C10:[20.4,19.2,90], R22:[22.6,18.8,0],
  L6:[13.0,23.4,90], C18:[14.0,25.5,270], C11:[16.0,25.5,270],
  C19:[5.0,25.8,270], C20:[5.0,28.2,270],
  C8:[29.5,27.0,0], C7:[27.5,27.0,180], L4:[25.5,27.0,0],
  L23:[27.5,18.7,90], C46:[25.5,18.7,270], C43:[29.5,23.0,90]
};
const all = await eda.pcb_PrimitiveComponent.getAll();
const byRef = Object.fromEntries(all.map(c => [c.getState_Designator(), c]));
for (const ref of Object.keys(placement)) if (!byRef[ref]) throw new Error('缺少器件 '+ref);
for (const [ref,[x,y,rotation]] of Object.entries(placement)) {
  await eda.pcb_PrimitiveComponent.modify(byRef[ref].getState_PrimitiveId(), {x:mm(x),y:mm(y),rotation});
}
const saved = await eda.pcb_Document.save();
if (!saved) throw new Error('一级射频布局保存失败');
await new Promise(r => setTimeout(r, 1500));
const readback = [];
for (const c of await eda.pcb_PrimitiveComponent.getAll()) {
  const ref = c.getState_Designator();
  if (!(ref in placement)) continue;
  const id = c.getState_PrimitiveId();
  readback.push({ref,requested:placement[ref],xMm:c.getState_X()*0.0254,yMm:c.getState_Y()*0.0254,rotation:c.getState_Rotation(),bbox:await eda.pcb_Primitive.getPrimitivesBBox([id])});
}
const drcPassed = await eda.pcb_Drc.check(true,false,false);
return {saved,count:readback.length,readback,drcPassed};
