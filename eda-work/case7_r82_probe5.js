// 探测 sch_Document 方法与切页正确姿势
const out = {docMethods: Object.keys(eda.sch_Document||{}), edcMethods: Object.keys(eda.dmt_EditorControl||{})};
const pageUuid='1643c4aa4ecc645';
try{ const r = await eda.sch_Document.open('5da3c7180c2b4eb09df36a0045f82e65','SCH_Handheld_Mainboard',pageUuid); out.openResult = String(r).slice(0,100);}catch(e){out.openErr=String(e.message||e);}
try{ await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000}); }catch(e){out.werr=String(e.message||e);}
await new Promise(r=>setTimeout(r,1500));
const wires=(await eda.sch_PrimitiveWire.getAll())||[];
out.sample = wires.slice(0,3).map(w=>{const s=w.getState_Line().map(Math.round);return {s, n:String(w.getState_Net()||'')};});
out.count=wires.length;
return out;
