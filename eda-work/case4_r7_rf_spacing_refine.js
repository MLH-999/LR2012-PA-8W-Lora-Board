const pcbUuid = 'd20fcd23e9f4b231';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId,60000))) throw new Error('PCB未就绪');
const mm = v => v/0.0254;
const placement = {
  Y2:[9,27.8,90], Q1:[26.8,22.6,270],
  L2:[12.6,21.24,0], L3:[16.5,21.24,0], L20:[22.9,21.24,0],
  L22:[29.6,21.24,0], C48:[31.4,21.24,0],
  C56:[31.0,18.6,270], L30:[31.0,15.5,270],
  L31:[30.4,10.144,180], C62:[33.6,10.144,0], C61:[33.6,13.2,270]
};
const all = await eda.pcb_PrimitiveComponent.getAll();
const byRef = Object.fromEntries(all.map(c=>[c.getState_Designator(),c]));
for (const ref of Object.keys(placement)) if (!byRef[ref]) throw new Error('缺少器件 '+ref);
for (const [ref,[x,y,rotation]] of Object.entries(placement)) await eda.pcb_PrimitiveComponent.modify(byRef[ref].getState_PrimitiveId(),{x:mm(x),y:mm(y),rotation});
const saved = await eda.pcb_Document.save();
if (!saved) throw new Error('射频间距修正保存失败');
await new Promise(r=>setTimeout(r,1200));
const readback=[];
for (const c of await eda.pcb_PrimitiveComponent.getAll()) {
  const ref=c.getState_Designator(); if (!(ref in placement)) continue;
  readback.push({ref,requested:placement[ref],xMm:c.getState_X()*0.0254,yMm:c.getState_Y()*0.0254,rotation:c.getState_Rotation(),bbox:await eda.pcb_Primitive.getPrimitivesBBox([c.getState_PrimitiveId()])});
}
const drcPassed=await eda.pcb_Drc.check(true,false,false);
return {saved,count:readback.length,readback,drcPassed};
