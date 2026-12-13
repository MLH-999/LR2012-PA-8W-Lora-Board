// R83 试点: U4右侧4根桩线的网络标签属性删除(旗标兜底命名)
const pageUuid='c6d0621ca8032a81';
const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
try{await eda.dmt_EditorControl.activateDocument(tab||pageUuid);}catch(e){}
await eda.dmt_EditorControl.waitForDocumentReady(tab||pageUuid, 30000);
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
await new Promise(r=>setTimeout(r,800));
const targetLines = [[455,615,475,615],[455,625,475,625],[455,635,475,635],[455,645,475,645]];
const wires=(await eda.sch_PrimitiveWire.getAll())||[];
const ids=[];
for(const w of wires){
  const l=w.getState_Line().map(Math.round);
  for(const t of targetLines){
    if(JSON.stringify(l)===JSON.stringify(t)){ ids.push(w.getState_PrimitiveId()); break; }
  }
}
const attrs=(await eda.sch_PrimitiveAttribute.getAll())||[];
const delIds=[];
for(const a of attrs){
  try{
    const p=a.getState_ParentPrimitiveId&&a.getState_ParentPrimitiveId();
    if(p&&ids.includes(p)){
      const v=String(a.getState_Value&&a.getState_Value()||'');
      const x=Math.round(a.getState_X()), y=Math.round(a.getState_Y());
      if(v && x>0) delIds.push({id:a.getState_PrimitiveId?a.getState_PrimitiveId():null, v, x, y});
    }
  }catch(e){}
}
const validIds = delIds.filter(d=>d.id).map(d=>d.id);
let delResult=null;
if(validIds.length){
  delResult = await eda.sch_PrimitiveObject.delete(validIds);
}
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
return {wireIds:ids, delLabels:delIds, delResult};
