const projectId='d68c5dab861e46ecb125114904b982b4';
const out={pages:{}};
const project=await eda.dmt_Project.getCurrentProjectInfo();
if(!project||project.uuid!==projectId)throw new Error('Unexpected project');
for(const [name,uuid] of [['P22','8176075c0e165cd6'],['P23','8dffb45725eac925']]){
 const tab=await eda.dmt_EditorControl.openDocument(uuid);await eda.dmt_EditorControl.waitForDocumentReady(tab||uuid,30000);
 const components=(await eda.sch_PrimitiveComponent.getAll())||[];
 const wires=(await eda.sch_PrimitiveWire.getAll())||[];
 const parts=[];
 for(const c of components.filter(c=>c.componentType==='part')){
  const r=await eda.sch_SourcePrimitiveComponent.get({projectId,schematicName:'Schematic1',pageName:name,designator:c.designator});
  parts.push(r&&r.value?r.value:{designator:c.designator,error:r});
 }
 out.pages[name]={tab,components,wires,parts};
}
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
out.erc=await eda.sch_Drc.check(false,false,true);
const f=await eda.sch_ManufactureData.getNetlistFile('repair_p22p23_before','Protel2');out.netlist=await f.text();
return out;
