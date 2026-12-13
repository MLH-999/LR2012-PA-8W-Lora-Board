// R82 探测: P2导线+标签+器件坐标 dump
const projectId='5da3c7180c2b4eb09df36a0045f82e65', schematicName='SCH_Handheld_Mainboard';
const pageUuid='c6d0621ca8032a81';
const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab||pageUuid, 30000);
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
await new Promise(r=>setTimeout(r,600));
const wires=(await eda.sch_PrimitiveWire.getAll())||[];
const attrs=(await eda.sch_PrimitiveAttribute.getAll())||[];
const comps=(await eda.sch_PrimitiveComponent.getAll())||[];
const dw = wires.map(w=>{const s=w.getState_Line()||[];return {id:w.getState_PrimitiveId(),line:s.map(Math.round)};});
const names=['U4','U5','C12','C13','C14','C20','C21','C22','C26','C27','L2','L3'];
const dc = [];
for(const c of comps){const d=c.getState_Designator&&c.getState_Designator(); if(d&&names.includes(d)){const p=c.getState_Position?c.getState_Position():null; dc.push({d, x:Math.round(p&&p.x), y:Math.round(p&&p.y)});}}
const labs = [];
for(const a of attrs){try{const t=String(a.getState_Text&&a.getState_Text()||''); if(!t)continue; labs.push({x:Math.round(a.getState_X&&a.getState_X()),y:Math.round(a.getState_Y&&a.getState_Y()),text:t.slice(0,30)});}catch(e){}}
return {nwires:dw.length, comps:dc, labels:labs, wires:dw};
