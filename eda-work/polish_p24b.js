const id={projectId:'d68c5dab861e46ecb125114904b982b4',schematicName:'Schematic1',pageName:'P24_MAINBOARD'};
const tab=await eda.dmt_EditorControl.openDocument('45a2954c3a21517d');
await eda.dmt_EditorControl.waitForDocumentReady(tab||'45a2954c3a21517d',30000);
const check=(r,l)=>{if(!r||r.ok===false)throw new Error(l+': '+JSON.stringify(r&&r.error));return r;};
const wires=await eda.sch_PrimitiveWire.getAll();
if(!(wires||[]).some(w=>w.primitiveId==='d6e26bffaac52d07')) throw new Error('P24 not current');
const wset=new Set(wires.map(w=>w.primitiveId));
const attrs=await eda.sch_PrimitiveAttribute.getAll();
const out={del:[],moved:[]};
for(const a of (attrs||[])){
  if(a.key!=='Name'||!wset.has(a.parentPrimitiveId)) continue;
  const net=typeof a.value==='string'? a.value : (a.value&&a.value.net);
  if(net==='BAT_SYS'&&a.parentPrimitiveId==='ccaeb104cedcf4f3'){
    check(await eda.sch_SourcePrimitiveAttribute.removeNetLabel({...id,primitiveId:a.primitiveId}),'del vin bat');
    out.del.push('BAT_SYS@VIN');
  } else if(net==='BAT_SYS'&&a.parentPrimitiveId==='d6e26bffaac52d07'&&a.x===250){
    check(await eda.sch_SourcePrimitiveAttribute.removeNetLabel({...id,primitiveId:a.primitiveId}),'del trunk bat');
    check(await eda.sch_SourcePrimitiveAttribute.addNetLabel({...id,primitiveId:'d6e26bffaac52d07',net:'BAT_SYS',x:290,y:415,rotation:0}),'readd bat');
    out.moved.push('BAT_SYS 250->290');
  }
}
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
const erc=await eda.sch_Drc.check(false,false,true);
let t='';
for(let i=0;i<4;i++){
  const f=await eda.sch_ManufactureData.getNetlistFile('Protel2');
  const s=await f.text();
  const str=typeof s==='string'?s:JSON.stringify(s);
  if(str.length>100){t=str;break;}
  await new Promise(r=>setTimeout(r,3000));
}
const save=await eda.sch_Document.save();
return JSON.stringify({out, ercErrors:(erc||[]).filter(e=>e.type==='error').length, save, nl:t});
