// R84: U4/U5标签移到桩线远端 + 删测试线
const projectId='5da3c7180c2b4eb09df36a0045f82e65', schematicName='SCH_Handheld_Mainboard';
const pageName='P2_POWER', pageUuid='c6d0621ca8032a81';
const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
try{await eda.dmt_EditorControl.activateDocument(tab||pageUuid);}catch(e){}
await eda.dmt_EditorControl.waitForDocumentReady(tab||pageUuid, 30000);
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
await new Promise(r=>setTimeout(r,800));

// 1) 删除测试线 CANARY_SRC/SRCTEST
const wires=(await eda.sch_PrimitiveWire.getAll())||[];
const junk=wires.filter(w=>{const l=w.getState_Line().map(Math.round); return (l[0]===990&&(l[1]===20||l[1]===30));}).map(w=>w.getState_PrimitiveId());
let junkDel=null;
if(junk.length) junkDel=await eda.sch_PrimitiveObject.delete(junk);

// 2) U4右侧: 标签已删,重加在远端(472,y)
const readd=[
  {line:[455,615,475,615], net:'SW_7V2', x:472, y:615},
  {line:[455,625,475,625], net:'BST_7V2', x:472, y:625},
  {line:[455,635,475,635], net:'SS_7V2', x:472, y:635},
  {line:[455,645,475,645], net:'FB_7V2', x:472, y:645},
];
// 3) 移动目标: 引脚端(385/455) -> 远端(368/472)
const moves=[
  {line:[385,615,365,615], net:'MCU-GND', x:368, y:615},
  {line:[385,625,365,625], net:'BAT_SYS', x:368, y:625},
  {line:[385,635,365,635], net:'BAT_SYS', x:368, y:635},
  {line:[385,345,365,345], net:'MCU-GND', x:368, y:345},
  {line:[385,355,365,355], net:'BAT_SYS', x:368, y:355},
  {line:[385,365,365,365], net:'BAT_SYS', x:368, y:365},
  {line:[455,345,475,345], net:'SW_3V6', x:472, y:345},
  {line:[455,355,475,355], net:'BST_3V6', x:472, y:355},
  {line:[455,365,475,365], net:'SS_3V6', x:472, y:365},
  {line:[455,375,475,375], net:'FB_3V6', x:472, y:375},
];
const wireByLine=new Map();
for(const w of (await eda.sch_PrimitiveWire.getAll())||[]){
  wireByLine.set(JSON.stringify(w.getState_Line().map(Math.round)), w);
}
// 找标签属性(parent=导线)并删除
const attrs=(await eda.sch_PrimitiveAttribute.getAll())||[];
const attrByParent=new Map();
for(const a of attrs){
  try{
    const p=a.getState_ParentPrimitiveId&&a.getState_ParentPrimitiveId();
    const v=String(a.getState_Value&&a.getState_Value()||'');
    const x=Math.round(a.getState_X()), y=Math.round(a.getState_Y());
    if(p&&v&&x>0){ if(!attrByParent.has(p))attrByParent.set(p,[]); attrByParent.get(p).push({id:a.getState_PrimitiveId(), v, x, y}); }
  }catch(e){}
}
const done=[], failed=[];
async function relabel(t){
  const w=wireByLine.get(JSON.stringify(t.line));
  if(!w){failed.push({t,err:'no wire'});return;}
  const id=w.getState_PrimitiveId();
  const old=attrByParent.get(id)||[];
  for(const o of old){ try{ await eda.sch_PrimitiveObject.delete([o.id]); }catch(e){} }
  const r=await eda.sch_SourcePrimitiveAttribute.addNetLabel({projectId, schematicName, pageName, primitiveId:id, net:t.net, x:t.x, y:t.y});
  if(r&&r.ok===false) failed.push({t,err:JSON.stringify(r.error).slice(0,120)}); else done.push(t.net+'@'+t.line);
}
for(const t of readd.concat(moves)){ await relabel(t); }
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
return {junkDel, done, failed};
