const id={projectId:'d68c5dab861e46ecb125114904b982b4',schematicName:'Schematic1',pageName:'P24_MAINBOARD'};
const tab=await eda.dmt_EditorControl.openDocument('45a2954c3a21517d');
await eda.dmt_EditorControl.waitForDocumentReady(tab||'45a2954c3a21517d',30000);
const check=(r,l)=>{if(!r||r.ok===false)throw new Error(l+': '+JSON.stringify(r&&r.error));return r;};
const wires=await eda.sch_PrimitiveWire.getAll();
if(!(wires||[]).some(w=>w.primitiveId==='d6e26bffaac52d07')) throw new Error('P24 not current');
const wset=new Set(wires.map(w=>w.primitiveId));
const attrs=await eda.sch_PrimitiveAttribute.getAll();
const out={steps:[]};
// 1) remove BAT label on old trunk
for(const a of (attrs||[])){
  if(a.key==='Name'&&wset.has(a.parentPrimitiveId)&&a.parentPrimitiveId==='d6e26bffaac52d07'){
    check(await eda.sch_SourcePrimitiveAttribute.removeNetLabel({...id,primitiveId:a.primitiveId}),'rm label');
    out.steps.push('rm trunk label');
  }
}
// 2) remove EN stub (label-merge fiction) 
check(await eda.sch_SourcePrimitiveWire.remove({...id,primitiveId:'ccaeb104cedcf4f3'}),'rm stub');
out.steps.push('rm EN stub');
// 3) rebuild trunk: endpoint at EN pin (485,425), VIN pin (485,415) as bend
check(await eda.sch_SourcePrimitiveWire.remove({...id,primitiveId:'d6e26bffaac52d07'}),'rm trunk');
const t=check(await eda.sch_SourcePrimitiveWire.add({...id,line:[[250,415],[315,415],[380,415],[485,415],[485,425]]}),'add trunk');
const tid=t.value.primitiveId;
out.steps.push('trunk rebuilt '+tid.slice(0,8));
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
// 4) re-add BAT_SYS label mid-trunk
check(await eda.sch_SourcePrimitiveAttribute.addNetLabel({...id,primitiveId:tid,net:'BAT_SYS',x:290,y:415,rotation:0}),'label');
out.steps.push('label@290,415');
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
const erc=await eda.sch_Drc.check(false,false,true);
let nl='';
for(let i=0;i<4;i++){
  const f=await eda.sch_ManufactureData.getNetlistFile('Protel2');
  const s=await f.text();
  const str=typeof s==='string'?s:JSON.stringify(s);
  if(str.length>100){nl=str;break;}
  await new Promise(r=>setTimeout(r,3000));
}
const save=await eda.sch_Document.save();
return JSON.stringify({out, ercErrors:(erc||[]).filter(e=>e.type==='error').length, save, nl, newTrunk:tid});
