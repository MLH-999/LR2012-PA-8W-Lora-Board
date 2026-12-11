const pcbUuid='d20fcd23e9f4b231';
const tabId=await eda.dmt_EditorControl.openDocument(pcbUuid);
if(!tabId||!(await eda.dmt_EditorControl.waitForDocumentReady(tabId,60000)))throw new Error('PCB未就绪');
const mm=v=>v/0.0254;
const placement={
  FB1:[9,17,0],C16:[12.5,17,90],C17:[14.5,17,90],
  L7:[3,17.5,0],FB2:[6.5,17.5,0],C52:[3,15,270],C53:[5,15,270],
  C54:[3,19.7,270],C55:[5,19.7,270],FB3:[3,22,0],
  C14:[9,14.7,90],R4:[11.5,14.5,0],C21:[13.5,14.5,90],
  C13:[34.5,27.5,270],C15:[36.5,27.5,270],
  C45:[20,4,90],C44:[22,4,90],C47:[24,4,90],
  C49:[13.5,12.2,90],C50:[15.5,12.2,90],C51:[17.5,12.2,90],
  Q3:[13.5,9.5,0],R23:[16,10.144,0],R24:[16,7.8,90],
  R31:[19.4,10.144,0],R32:[19.4,8,90],
  C66:[3,6,90],C67:[5.5,6,90],C68:[8,6,90],
  T1:[11,4.5,0],R20:[14,4.5,0],R21:[14,2.4,270],
  R5:[7,11.5,0],R6:[7,9.5,0],
  R3:[29,25,180],R1:[38.5,21,0],R2:[38.5,18.5,90],D3:[39,24,90],
  C65:[32.3,4,180],C64:[35.5,4,180],C63:[38.5,4,90],FB4:[38.5,8.5,180],
  C43:[30,23,90],L22:[29.9,21.24,0],C48:[31.6,21.24,0]
};
const all=await eda.pcb_PrimitiveComponent.getAll();
const byRef=Object.fromEntries(all.map(c=>[c.getState_Designator(),c]));
for(const ref of Object.keys(placement))if(!byRef[ref])throw new Error('缺少器件 '+ref);
for(const [ref,[x,y,rotation]] of Object.entries(placement))await eda.pcb_PrimitiveComponent.modify(byRef[ref].getState_PrimitiveId(),{x:mm(x),y:mm(y),rotation});
const saved=await eda.pcb_Document.save();if(!saved)throw new Error('电源控制布局保存失败');
await new Promise(r=>setTimeout(r,1500));
const readback=[];
for(const c of await eda.pcb_PrimitiveComponent.getAll()){
  const ref=c.getState_Designator();if(!(ref in placement))continue;
  readback.push({ref,requested:placement[ref],xMm:c.getState_X()*0.0254,yMm:c.getState_Y()*0.0254,rotation:c.getState_Rotation(),bbox:await eda.pcb_Primitive.getPrimitivesBBox([c.getState_PrimitiveId()])});
}
const drcPassed=await eda.pcb_Drc.check(true,false,false);
return{saved,count:readback.length,readback,drcPassed};
