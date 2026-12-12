const projectId='5da3c7180c2b4eb09df36a0045f82e65';
const schematicUuid='c59b414f8abbd8a4';
const expected=[
  ['P1_CHARGER','1643c4caa4ecc645'],
  ['P2_POWER','c6d0621ca8032a81'],
  ['P3_MODPOWER','855a05dd6ee8baa9'],
  ['P4_MCU_HMI','c55c15acd9947f77'],
  ['P5_MODULES','dd91f168753a1550']
];
const out={before:{},after:{},closed:{},opened:{}};
const project=await eda.dmt_Project.getCurrentProjectInfo();
if(!project||project.uuid!==projectId)throw new Error('Unexpected project: '+JSON.stringify(project));
async function snapshot(name,uuid){
  const tab=await eda.dmt_EditorControl.openDocument(uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab||uuid,30000);
  await new Promise(r=>setTimeout(r,500));
  const all=(await eda.sch_PrimitiveComponent.getAll())||[];
  const wires=(await eda.sch_PrimitiveWire.getAll())||[];
  return {tab,parts:all.filter(c=>c.componentType==='part').map(c=>({primitiveId:c.primitiveId,designator:c.designator,x:c.x,y:c.y,rotation:c.rotation,device:c.device||c.name,footprint:c.footprint,properties:c.properties})),
    netflags:all.filter(c=>c.componentType==='netflag').map(c=>({primitiveId:c.primitiveId,net:c.net,x:c.x,y:c.y,rotation:c.rotation})),
    otherComponents:all.filter(c=>c.componentType!=='part'&&c.componentType!=='netflag').map(c=>({primitiveId:c.primitiveId,componentType:c.componentType,net:c.net,x:c.x,y:c.y})),
    wires:wires.map(w=>({primitiveId:w.primitiveId,line:w.line}))};
}
for(const [name,uuid] of expected){out.before[name]=await snapshot(name,uuid);}
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
out.savedBeforeClose=await eda.sch_Document.save();
for(const [name] of expected){const tab=out.before[name].tab;out.closed[name]=await eda.dmt_EditorControl.closeDocument(tab);}
await new Promise(r=>setTimeout(r,2000));
out.openedProject=await eda.dmt_Project.openProject(projectId);
out.projectReady=await eda.dmt_Project.waitForReady(projectId,60000);
for(const [name,uuid] of expected){out.after[name]=await snapshot(name,uuid);out.opened[name]=out.after[name].tab;}
out.schematic=await eda.dmt_Schematic.getSchematicInfo(schematicUuid);
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
out.erc=await eda.sch_Drc.check(false,false,true);
const f=await eda.sch_ManufactureData.getNetlistFile('case5_r37_online_reopen','Protel2');
out.netlist=await f.text();
return out;
