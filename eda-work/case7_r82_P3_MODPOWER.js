// R82 P1全量: 导线+器件引脚+标签属性(带父级)
const pageUuid='855a05dd6ee8baa9';
const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
try{await eda.dmt_EditorControl.activateDocument(tab||pageUuid);}catch(e){}
await eda.dmt_EditorControl.waitForDocumentReady(tab||pageUuid, 30000);
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
await new Promise(r=>setTimeout(r,1000));
const wires=(await eda.sch_PrimitiveWire.getAll())||[];
const comps=(await eda.sch_PrimitiveComponent.getAll())||[];
const attrs=(await eda.sch_PrimitiveAttribute.getAll())||[];
const dw=[]; for(const w of wires){try{dw.push({id:w.getState_PrimitiveId(), line:w.getState_Line().map(Math.round), net:String(w.getState_Net()||'')});}catch(e){}}
const dcomp=[];
for(const c of comps){
  const d=c.getState_Designator&&c.getState_Designator();
  let pins=[];
  try{const ps=await c.getAllPins(); pins=ps.map(p=>({n:String(p.pinNumber),x:Math.round(p.x),y:Math.round(p.y)}));}catch(e){}
  let bbox=null; try{const b=c.getState_Bbox&&c.getState_Bbox(); if(b)bbox={x:Math.round(b.x),y:Math.round(b.y),w:Math.round(b.width||b.w||0),h:Math.round(b.height||b.h||0)};}catch(e){}
  dcomp.push({d, name:c.getState_Name&&c.getState_Name(), pins, bbox});
}
const dattr=[];
for(const a of attrs){
  try{
    const v=String(a.getState_Value&&a.getState_Value()||'');
    if(!v)continue;
    dattr.push({parent:a.getState_ParentPrimitiveId&&a.getState_ParentPrimitiveId(), x:Math.round(a.getState_X()), y:Math.round(a.getState_Y()), v:v.slice(0,24)});
  }catch(e){}
}
return {page:'P3_MODPOWER', nwires:dw.length, wires:dw, comps:dcomp, attrs:dattr};
