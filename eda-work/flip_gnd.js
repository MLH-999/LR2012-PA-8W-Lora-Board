const id={projectId:'d68c5dab861e46ecb125114904b982b4',schematicName:'Schematic1',pageName:'P24_MAINBOARD'};
const tab=await eda.dmt_EditorControl.openDocument('45a2954c3a21517d');
await eda.dmt_EditorControl.waitForDocumentReady(tab||'45a2954c3a21517d',30000);
const check=(r,l)=>{if(!r||r.ok===false)throw new Error(l+': '+JSON.stringify(r&&r.error));return r;};
const comps=await eda.sch_PrimitiveComponent.getAll();
// 线从上方来的8颗：(250,472)(315,472)(380,472)(610,615)(830,537)(895,537)(960,537)(700,727)
const FLIP=[[250,472],[315,472],[380,472],[610,615],[830,537],[895,537],[960,537],[700,727]];
const out={removed:0,readded:0};
for(const c of (comps||[])){
  if(c.designator) continue;
  const m=FLIP.find(f=>f[0]===c.x&&f[1]===c.y);
  if(m){
    check(await eda.sch_SourcePrimitiveComponent.remove({...id,primitiveId:c.primitiveId}),'rm flag');
    out.removed++;
  }
}
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
for(const f of FLIP){
  check(await eda.sch_SourcePrimitiveComponent.addNetFlag({...id,type:'Ground',net:'GND',x:f[0],y:f[1],rotation:180}),'add flag');
  out.readded++;
}
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
const erc=await eda.sch_Drc.check(false,false,true);
let nl='';
for(let i=0;i<5;i++){
  const f=await eda.sch_ManufactureData.getNetlistFile('Protel2');
  const s=await f.text();
  const str=typeof s==='string'?s:JSON.stringify(s);
  if(str.length>100){nl=str;break;}
  await new Promise(r=>setTimeout(r,3000));
}
const save=await eda.sch_Document.save();
return JSON.stringify({out, ercErrors:(erc||[]).filter(e=>e.type==='error').length, save, nl});
