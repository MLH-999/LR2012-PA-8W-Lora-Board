const projectId='d68c5dab861e46ecb125114904b982b4',pageUuid='8dffb45725eac925',id={projectId,schematicName:'Schematic1',pageName:'P23'},out={removed:[],added:[]};
const tab=await eda.dmt_EditorControl.openDocument(pageUuid);await eda.dmt_EditorControl.waitForDocumentReady(tab||pageUuid,30000);
const targets=new Set([
'215,400,300,400','300,400,380,400','380,400,440,400','300,390,300,400','380,390,380,400',
'480,400,510,400','510,400,540,400','540,400,545,400','510,385,510,400','540,360,540,400',
'870,300,910,300','910,300,965,300','910,290,910,300']);
for(const w of(await eda.sch_PrimitiveWire.getAll())||[]){const a=w.line||[];if(a.length===4&&targets.has(a.join(','))){const r=await eda.sch_SourcePrimitiveWire.remove({...id,primitiveId:w.primitiveId});if(r&&r.ok===false)throw new Error(JSON.stringify(r.error));out.removed.push(a.join(','));}}
for(const [name,line] of [
 ['INPUT_MATCH',[[215,400],[300,400],[300,390],[300,400],[380,400],[380,390],[380,400],[440,400]]],
 ['GATE_BIAS',[[480,400],[510,400],[510,385],[510,400],[540,400],[540,360],[540,400],[545,400]]],
 ['OUTPUT_MATCH',[[870,300],[910,300],[910,290],[910,300],[965,300]]]
]){const r=await eda.sch_SourcePrimitiveWire.add({...id,line});if(r&&r.ok===false)throw new Error(name+JSON.stringify(r.error));out.added.push({name,line});}
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});await eda.dmt_EditorControl.openDocument(pageUuid);out.erc=await eda.sch_Drc.check(false,false,true);const f=await eda.sch_ManufactureData.getNetlistFile('repair_r4_p23_polylines','Protel2');out.netlist=await f.text();out.saved=await eda.sch_Document.save();return out;
