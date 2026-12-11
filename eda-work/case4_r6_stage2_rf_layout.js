const pcbUuid = 'd20fcd23e9f4b231';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('PCB未就绪');
const mm = v => v / 0.0254;
const placement = {
  C56:[31.0,19.5,270], L30:[31.0,16.3,270], C57:[34.0,18.0,270], C58:[36.2,18.0,270],
  C69:[22.0,12.8,270], R30:[22.0,10.144,0],
  C59:[23.8,7.1,90], C60:[26.2,7.1,90], C70:[31.0,7.1,90],
  L31:[28.4,10.144,180], C61:[32.0,13.2,270], C62:[32.0,10.144,0],
  L32:[27.5,3.6,90]
};
const all = await eda.pcb_PrimitiveComponent.getAll();
const byRef = Object.fromEntries(all.map(c => [c.getState_Designator(),c]));
for (const ref of Object.keys(placement)) if (!byRef[ref]) throw new Error('缺少器件 '+ref);
for (const [ref,[x,y,rotation]] of Object.entries(placement)) {
  await eda.pcb_PrimitiveComponent.modify(byRef[ref].getState_PrimitiveId(),{x:mm(x),y:mm(y),rotation});
}
const saved = await eda.pcb_Document.save();
if (!saved) throw new Error('二级射频布局保存失败');
await new Promise(r => setTimeout(r,1500));
const readback = [];
for (const c of await eda.pcb_PrimitiveComponent.getAll()) {
  const ref = c.getState_Designator();
  if (!(ref in placement)) continue;
  readback.push({ref,requested:placement[ref],xMm:c.getState_X()*0.0254,yMm:c.getState_Y()*0.0254,rotation:c.getState_Rotation(),bbox:await eda.pcb_Primitive.getPrimitivesBBox([c.getState_PrimitiveId()])});
}
const drcPassed = await eda.pcb_Drc.check(true,false,false);
return {saved,count:readback.length,readback,drcPassed};
