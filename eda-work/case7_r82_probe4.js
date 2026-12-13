// R82 探测4: P1 Type-C区 导线+标签+USB1引脚
const pageUuid='1643c4aa4ecc645';
const tab = await eda.dmt_EditorControl.openDocument(pageUuid); try{await eda.dmt_EditorControl.activateDocument(tab||pageUuid);}catch(e){}
await eda.dmt_EditorControl.waitForDocumentReady(tab||pageUuid, 30000);
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
await new Promise(r=>setTimeout(r,600));
const wires=(await eda.sch_PrimitiveWire.getAll())||[];
const attrs=(await eda.sch_PrimitiveAttribute.getAll())||[];
const comps=(await eda.sch_PrimitiveComponent.getAll())||[];
const wn=[]; for(const w of wires){try{const n=String(w.getState_Net()||'');const s=w.getState_Line().map(Math.round); if(n) wn.push({line:s,net:n});}catch(e){}}
let usbPins=[]; for(const c of comps){const d=c.getState_Designator&&c.getState_Designator(); if(d==='USB1'){try{const ps=await c.getAllPins(); usbPins=ps.map(p=>({n:p.pinNumber,x:Math.round(p.x),y:Math.round(p.y)}));}catch(e){}}}
const labs=[]; for(const a of attrs){try{const t=String(a.getState_Value&&a.getState_Value()||''); if(t&&/GND|VBUS|SBU|CC|D1|D2|DP|DN|A1|B1|A4|B4/.test(t)){labs.push({t:t.slice(0,20),x:Math.round(a.getState_X()),y:Math.round(a.getState_Y())});}}catch(e){}}
return {nwires:wires.length, nNamed:wn.length, namedWires:wn, usbPins, labs:labs.slice(0,80)};
