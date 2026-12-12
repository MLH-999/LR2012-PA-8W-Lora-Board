const projectId='d68c5dab861e46ecb125114904b982b4',pageUuid='8176075c0e165cd6',id={projectId,schematicName:'Schematic1',pageName:'P22'},out={removed:[]};
const tab=await eda.dmt_EditorControl.openDocument(pageUuid);await eda.dmt_EditorControl.waitForDocumentReady(tab||pageUuid,30000);
const ids=['03855e301384d432','235905eeda2c0228','bf97de2e609206b1','48e8a0313fdfa5dd','2ff2cfe442284736','e23e8a1927b3e370','2c935d62de50bdfa','883b1b39d7a2a8c2'];
for(const primitiveId of ids){const r=await eda.sch_SourcePrimitiveWire.remove({...id,primitiveId});if(r&&r.ok===false)throw new Error(primitiveId+' '+JSON.stringify(r.error));out.removed.push(primitiveId);}
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});await eda.dmt_EditorControl.openDocument(pageUuid);out.erc=await eda.sch_Drc.check(false,false,true);const f=await eda.sch_ManufactureData.getNetlistFile('repair_r5_p22_clean','Protel2');out.netlist=await f.text();out.saved=await eda.sch_Document.save();return out;
