// R85 通用: P2其余命名桩标签全部移到远端(避开器件脚/旗标4mil)
const projectId='5da3c7180c2b4eb09df36a0045f82e65', schematicName='SCH_Handheld_Mainboard';
const pages={'P1_CHARGER':'1643c4caa4ecc645','P2_POWER':'c6d0621ca8032a81','P3_MODPOWER':'855a05dd6ee8baa9','P4_MCU_HMI':'c55c15acd9947f77','P5_MODULES':'dd91f168753a1550'};
const _a=(typeof __CLI__!=='undefined'&&__CLI__.args)||{};
const pageName=_a.pageName||'P2_POWER', pageUuid=pages[pageName];
const a=(typeof __CLI__!=='undefined'&&__CLI__.args)||{};
const targets=a.targets||[]; // [{line,net,x,y}]
const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
try{await eda.dmt_EditorControl.activateDocument(tab||pageUuid);}catch(e){}
await eda.dmt_EditorControl.waitForDocumentReady(tab||pageUuid, 30000);
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
await new Promise(r=>setTimeout(r,600));
const wires=(await eda.sch_PrimitiveWire.getAll())||[];
const wireByLine=new Map();
for(const w of wires){ wireByLine.set(JSON.stringify(w.getState_Line().map(Math.round)), w); }
const attrs=(await eda.sch_PrimitiveAttribute.getAll())||[];
const attrByParent=new Map();
for(const at of attrs){ try{
  const p=at.getState_ParentPrimitiveId&&at.getState_ParentPrimitiveId();
  const v=String(at.getState_Value&&at.getState_Value()||'');
  const x=Math.round(at.getState_X()), y=Math.round(at.getState_Y());
  if(p&&v&&x>0){ if(!attrByParent.has(p))attrByParent.set(p,[]); attrByParent.get(p).push({id:at.getState_PrimitiveId(),v,x,y}); }
}catch(e){} }
const done=[],failed=[],skipped=[];
for(const t of targets){
  const w=wireByLine.get(JSON.stringify(t.line));
  if(!w){failed.push({net:t.net,err:'no wire'});continue;}
  const id=w.getState_PrimitiveId();
  const old=attrByParent.get(id)||[];
  if(!old.length){skipped.push(t.net);continue;}
  for(const o of old){ try{ await eda.sch_PrimitiveObject.delete([o.id]); }catch(e){} }
  const r=await eda.sch_SourcePrimitiveAttribute.addNetLabel({projectId, schematicName, pageName, primitiveId:id, net:t.net, x:t.x, y:t.y});
  if(r&&r.ok===false) failed.push({net:t.net,err:JSON.stringify(r.error).slice(0,120)}); else done.push(t.net);
}
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
return {done,failed,skipped};
