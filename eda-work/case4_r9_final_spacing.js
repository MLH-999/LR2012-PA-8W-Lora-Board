const pcbUuid='d20fcd23e9f4b231';
const tabId=await eda.dmt_EditorControl.openDocument(pcbUuid);
if(!tabId||!(await eda.dmt_EditorControl.waitForDocumentReady(tabId,60000)))throw new Error('PCB未就绪');
const mm=v=>v/0.0254;
const placement={
  L5:[18.65,21.24,0],C40:[20.65,21.24,180],L20:[23.15,21.24,0],Q1:[27.1,22.6,270],
  L22:[30.2,21.24,0],C48:[31.9,21.24,0],C43:[30.3,23,90],
  U4:[32.4,24,90],J_ANT:[36.9,24,90],R3:[30.5,28.5,180],
  FB2:[6,17.5,0],R23:[16.4,10.144,0]
};
const all=await eda.pcb_PrimitiveComponent.getAll();const byRef=Object.fromEntries(all.map(c=>[c.getState_Designator(),c]));
for(const ref of Object.keys(placement))if(!byRef[ref])throw new Error('缺少器件 '+ref);
for(const [ref,[x,y,rotation]] of Object.entries(placement))await eda.pcb_PrimitiveComponent.modify(byRef[ref].getState_PrimitiveId(),{x:mm(x),y:mm(y),rotation});
const saved=await eda.pcb_Document.save();if(!saved)throw new Error('最终间距修正保存失败');
await new Promise(r=>setTimeout(r,1200));
const readback=[];for(const c of await eda.pcb_PrimitiveComponent.getAll()){
 const ref=c.getState_Designator();if(!(ref in placement))continue;
 readback.push({ref,requested:placement[ref],xMm:c.getState_X()*0.0254,yMm:c.getState_Y()*0.0254,rotation:c.getState_Rotation(),bbox:await eda.pcb_Primitive.getPrimitivesBBox([c.getState_PrimitiveId()])});
}
const drcPassed=await eda.pcb_Drc.check(true,false,false);return{saved,count:readback.length,readback,drcPassed};
