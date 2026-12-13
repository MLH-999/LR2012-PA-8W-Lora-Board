// R82 探测2: 元件引脚+网络标签对象
const pageUuid='c6d0621ca8032a81';
const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab||pageUuid, 30000);
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
await new Promise(r=>setTimeout(r,600));
const comps=(await eda.sch_PrimitiveComponent.getAll())||[];
const names=['U4','U5','C12','C13','C14','C20','C21','C22','C26','C27','L2','L3'];
const pins=[];
for(const c of comps){const d=c.getState_Designator&&c.getState_Designator(); if(!(d&&names.includes(d)))continue;
  try{const ps=await c.getAllPins(); for(const p of ps){pins.push({d, n:p.pinNumber, x:Math.round(p.x), y:Math.round(p.y)});}}catch(e){pins.push({d,err:String(e)});}}
// 找标签类图元
let nl=null, pl=null;
try{ nl=(await eda.sch_PrimitiveNetLabel.getAll())||[]; }catch(e){ nl='NA:'+e.message; }
return {pins, netlabelCount: Array.isArray(nl)?nl.length:nl, nlSample: Array.isArray(nl)? nl.slice(0,5).map(a=>{try{return {x:Math.round(a.getState_X()),y:Math.round(a.getState_Y()),t:String(a.getState_Text&&a.getState_Text())};}catch(e){return {err:String(e)}}}):null};
