const projectId='d68c5dab861e46ecb125114904b982b4';
const out={};
const project=await eda.dmt_Project.getCurrentProjectInfo();
if(!project||project.uuid!==projectId)throw new Error('Unexpected project');
const tab=await eda.dmt_EditorControl.openDocument('87d3349289e30d13');
await eda.dmt_EditorControl.waitForDocumentReady(tab||'87d3349289e30d13',30000);
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
out.components=(await eda.sch_PrimitiveComponent.getAll())||[];
out.wires=(await eda.sch_PrimitiveWire.getAll())||[];
out.parts=[];
for(const c of out.components.filter(c=>c.componentType==='part')){
 const r=await eda.sch_SourcePrimitiveComponent.get({projectId,schematicName:'Schematic1',pageName:'P21',designator:c.designator});
 out.parts.push(r&&r.value?r.value:{designator:c.designator,error:r});
}
out.erc=await eda.sch_Drc.check(false,false,true);
const f=await eda.sch_ManufactureData.getNetlistFile('power_audit_r1_current','Protel2');
out.netlist=await f.text();
return out;
