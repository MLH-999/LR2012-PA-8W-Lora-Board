const projectId='d68c5dab861e46ecb125114904b982b4',pageUuid='8dffb45725eac925',id={projectId,schematicName:'Schematic1',pageName:'P23'},out={removed:[],added:[]};
const tab=await eda.dmt_EditorControl.openDocument(pageUuid);await eda.dmt_EditorControl.waitForDocumentReady(tab||pageUuid,30000);
const targets=new Set(['140,400,440,400','480,400,545,400','870,300,995,300']);
for(const w of(await eda.sch_PrimitiveWire.getAll())||[]){const key=(w.line||[]).join(',');if(targets.has(key)){const r=await eda.sch_SourcePrimitiveWire.remove({...id,primitiveId:w.primitiveId});if(r&&r.ok===false)throw new Error(JSON.stringify(r.error));out.removed.push(key);}}
async function wire(x1,y1,x2,y2){const r=await eda.sch_SourcePrimitiveWire.add({...id,line:[[x1,y1],[x2,y2]]});if(r&&r.ok===false)throw new Error(JSON.stringify(r.error));out.added.push([x1,y1,x2,y2]);}
// Series capacitor C56 and every input shunt are explicit vertices.
await wire(140,400,185,400);await wire(215,400,300,400);await wire(300,400,380,400);await wire(380,400,440,400);
// Gate line split at C69 and R30 branch vertices.
await wire(480,400,510,400);await wire(510,400,540,400);await wire(540,400,545,400);
// Output line split at C61 and series capacitor C62.
await wire(870,300,910,300);await wire(910,300,965,300);
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});await eda.dmt_EditorControl.openDocument(pageUuid);out.erc=await eda.sch_Drc.check(false,false,true);const f=await eda.sch_ManufactureData.getNetlistFile('repair_r3_p23_vertices','Protel2');out.netlist=await f.text();out.saved=await eda.sch_Document.save();return out;
