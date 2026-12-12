const projectId='5da3c7180c2b4eb09df36a0045f82e65',schematicName='SCH_Handheld_Mainboard',pageName='P4_MCU_HMI',pageUuid='c55c15acd9947f77',SYS='0819f05c4eef4c71ace90d822a990e87';const id={projectId,schematicName,pageName};const check=(r,l)=>{if(r&&r.ok===false)throw new Error(l+': '+JSON.stringify(r.error));return r;};
const tab=await eda.dmt_EditorControl.openDocument(pageUuid);await eda.dmt_EditorControl.waitForDocumentReady(tab||pageUuid,30000);await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
async function getPart(d){const r=await eda.sch_SourcePrimitiveComponent.get({...id,designator:d});return r&&r.value;}
for(const d of ['R48','LED3']) {
  const p=await getPart(d); if(!p) continue;
  const wires=(await eda.sch_PrimitiveWire.getAll())||[];
  const flags=(await eda.sch_PrimitiveComponent.getAll())||[];
  for(const pin of p.pins) {
    for(const w of wires) {
      const a=w.line||[];
      if(a.length===4&&((a[0]===pin.x&&a[1]===pin.y)||(a[2]===pin.x&&a[3]===pin.y))) {
        const ex=a[0]===pin.x&&a[1]===pin.y?a[2]:a[0];
        const ey=a[0]===pin.x&&a[1]===pin.y?a[3]:a[1];
        check(await eda.sch_SourcePrimitiveWire.remove({...id,primitiveId:w.primitiveId}),'remove LED wire');
        for(const f of flags) if(f.componentType==='netflag'&&f.x===ex&&f.y===ey) check(await eda.sch_SourcePrimitiveComponent.removeNetFlag({...id,primitiveId:f.primitiveId}),'remove LED flag');
      }
    }
  }
  check(await eda.sch_SourcePrimitiveComponent.remove({...id,primitiveId:p.primitiveId}),'remove '+d);
}
await eda.sch_SourcePrimitiveComponent.add({...id,libraryUuid:projectId,name:'Res_0603',x:960,y:590,designator:'R48',rotation:0,properties:{Value:'1K'}});await eda.sch_SourcePrimitiveComponent.add({...id,libraryUuid:SYS,name:'NCD0603R1_C84263',x:1030,y:590,designator:'LED3',rotation:0,properties:{Value:'RED'}});await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
async function stub(d,num,net){const p=await getPart(d),pin=p.pins.find(x=>String(x.pinNumber)===String(num)),dir=pin.x>=p.x?1:-1,end=[pin.x+dir*20,pin.y];check(await eda.sch_SourcePrimitiveWire.add({...id,line:[[pin.x,pin.y],end]}),'wire');check(await eda.sch_SourcePrimitiveComponent.addNetFlag({...id,type:net==='MCU-GND'?'Ground':'Power',net,x:end[0],y:end[1],rotation:0}),'flag');}
await stub('R48','1','LED_RED');await stub('R48','2','RED_A');const led=await getPart('LED3');for(const pin of led.pins){const n=String(pin.pinName).toUpperCase();await stub('LED3',pin.pinNumber,n==='A'?'RED_A':'MCU-GND');}
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});const erc=await eda.sch_Drc.check(false,false,true);const f=await eda.sch_ManufactureData.getNetlistFile('case5_r23_mcu_final','Protel2');const netlist=await f.text();const saved=await eda.sch_Document.save();return{erc,netlist,saved};
