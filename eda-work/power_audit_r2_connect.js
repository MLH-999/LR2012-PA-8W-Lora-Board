const projectId='d68c5dab861e46ecb125114904b982b4',pageUuid='87d3349289e30d13';
const id={projectId,schematicName:'Schematic1',pageName:'P21'},out={added:[]};
const project=await eda.dmt_Project.getCurrentProjectInfo();
if(!project||project.uuid!==projectId)throw new Error('Unexpected project');
const tab=await eda.dmt_EditorControl.openDocument(pageUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab||pageUuid,30000);
const existing=(await eda.sch_PrimitiveWire.getAll())||[];
const signatures=new Set();
for(const w of existing){const a=w.line||[];for(let i=0;i+3<a.length;i+=4){const s=a.slice(i,i+4);signatures.add(s.join(','));signatures.add([s[2],s[3],s[0],s[1]].join(','));}}
async function wire(x1,y1,x2,y2){
 const key=[x1,y1,x2,y2].join(','),rev=[x2,y2,x1,y1].join(',');
 if(signatures.has(key)||signatures.has(rev))return;
 const r=await eda.sch_SourcePrimitiveWire.add({...id,line:[[x1,y1],[x2,y2]]});
 if(r&&r.ok===false)throw new Error('wire '+key+' '+JSON.stringify(r.error));
 signatures.add(key);signatures.add(rev);out.added.push([x1,y1,x2,y2]);
}
// P3V3 -> FB2 -> VBAT; both VBAT capacitors to GND.
await wire(515,150,540,150);
await wire(580,150,605,150);
await wire(530,190,530,210);
await wire(600,195,600,215);
await wire(530,250,530,270);
await wire(600,245,600,265);
// VPAX1/C54 and VPAX/C55 decoupling.
await wire(680,190,680,210);
await wire(750,190,750,210);
await wire(680,250,680,270);
await wire(750,250,750,270);
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
await eda.dmt_EditorControl.openDocument(pageUuid);
await new Promise(r=>setTimeout(r,1000));
const readback=(await eda.sch_PrimitiveWire.getAll())||[];
const actual=new Set();
for(const w of readback){const a=w.line||[];for(let i=0;i+3<a.length;i+=4){const s=a.slice(i,i+4);actual.add(s.join(','));actual.add([s[2],s[3],s[0],s[1]].join(','));}}
out.readbackMissing=out.added.filter(a=>!actual.has(a.join(',')));
if(out.readbackMissing.length)throw new Error('Wire readback missing: '+JSON.stringify(out.readbackMissing));
out.erc=await eda.sch_Drc.check(false,false,true);
if(out.erc.some(x=>x.type==='error'||x.type==='fatalError'))throw new Error('ERC error after power wiring');
const f=await eda.sch_ManufactureData.getNetlistFile('power_audit_r2_connected','Protel2');
out.netlist=await f.text();
out.saved=await eda.sch_Document.save();
return out;
