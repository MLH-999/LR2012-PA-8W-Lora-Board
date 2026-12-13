// R82 探测3: 属性对象方法 + 导线net名
const pageUuid='c6d0621ca8032a81';
const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab||pageUuid, 30000);
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
await new Promise(r=>setTimeout(r,600));
const attrs=(await eda.sch_PrimitiveAttribute.getAll())||[];
const info={total:attrs.length};
if(attrs.length){const a=attrs[0]; info.methods=Object.getOwnPropertyNames(Object.getPrototypeOf(a)).filter(m=>m.startsWith('get')||m.startsWith('set')).slice(0,40);}
// dump 全部属性 type/text/x/y via 各种getter尝试
const dump=[];
for(const a of attrs){try{
  const type=a.getState_Type?a.getState_Type():'?';
  let text=''; try{text=String(a.getState_Text?a.getState_Text():'')||'';}catch(e){}
  if(!text){try{text=String(a.getState_Value?a.getState_Value():'')||'';}catch(e){}}
  const x=a.getState_X?Math.round(a.getState_X()):null, y=a.getState_Y?Math.round(a.getState_Y()):null;
  dump.push({type,text:text.slice(0,25),x,y});
}catch(e){dump.push({err:String(e).slice(0,60)});}}
// 导线net名探测
const wires=(await eda.sch_PrimitiveWire.getAll())||[];
const wn=[];
for(const w of wires){try{const n=w.getState_Net?String(w.getState_Net()||''):''; const s=w.getState_Line().map(Math.round); if(n) wn.push({line:s,net:n});}catch(e){}}
return {info, attrs:dump, namedWires:wn};
