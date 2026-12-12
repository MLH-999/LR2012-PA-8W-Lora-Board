const projectId='5da3c7180c2b4eb09df36a0045f82e65',schematicUuid='c59b414f8abbd8a4',schematicName='SCH_Handheld_Mainboard',pageName='P5_MODULES',SYS='0819f05c4eef4c71ace90d822a990e87';
const out={placed:[],parts:{}};
const project=await eda.dmt_Project.getCurrentProjectInfo();if(!project||project.uuid!==projectId)throw new Error('Unexpected project');
let info=await eda.dmt_Schematic.getSchematicInfo(schematicUuid),page=info.page.find(p=>p.name===pageName);
if(!page){
 const uuid=await eda.dmt_Schematic.createSchematicPage(schematicUuid);
 let tab=await eda.dmt_EditorControl.openDocument(uuid);await eda.dmt_EditorControl.waitForDocumentReady(tab||uuid,30000);
 await eda.dmt_Schematic.modifySchematicPageName(uuid,pageName);await eda.dmt_Project.waitForReady();await eda.sch_Document.save();await new Promise(r=>setTimeout(r,1200));
 info=await eda.dmt_Schematic.getSchematicInfo(schematicUuid);page=info.page.find(p=>p.uuid===uuid);
 if(!page||page.name!==pageName){await eda.dmt_Schematic.modifySchematicPageName(uuid,pageName);await eda.dmt_Project.waitForReady();await eda.sch_Document.save();await new Promise(r=>setTimeout(r,1200));info=await eda.dmt_Schematic.getSchematicInfo(schematicUuid);page=info.page.find(p=>p.uuid===uuid);}
}
if(!page||page.name!==pageName)throw new Error('P5 rename failed '+JSON.stringify(page));out.page=page;
const id={projectId,schematicName,pageName};const tab=await eda.dmt_EditorControl.openDocument(page.uuid);await eda.dmt_EditorControl.waitForDocumentReady(tab||page.uuid,30000);
const existing=await eda.sch_PrimitiveComponent.getAll();out.existingCount=(existing||[]).length;
async function add(d,name,x,y,value){const r=await eda.sch_SourcePrimitiveComponent.add({...id,libraryUuid:SYS,name,x,y,designator:d,rotation:0,properties:{Value:value}});if(r&&r.ok===false)throw new Error('add '+d+' '+JSON.stringify(r.error));out.placed.push(d);}
const existingJ1=await eda.sch_SourcePrimitiveComponent.get({...id,designator:'J1'});out.existingJ1=existingJ1&&existingJ1.value;
if(!out.existingJ1){
 for(const [d,x,y,v] of [['J1',230,280,'LEFT CTRL'],['J2',230,470,'LEFT PWR DIO'],['J8',750,280,'RIGHT CTRL'],['J9',750,470,'RIGHT PWR DIO']])await add(d,'Header1X8',x,y,v);
 for(const [d,x,y,v] of [['J3',150,640,'LEFT ANT'],['J4',300,640,'LEFT GND'],['J10',670,640,'RIGHT ANT'],['J11',820,640,'RIGHT GND']])await add(d,'PH-2P立贴',x,y,v);
 await add('J12','U.FL-R-SMT-1(10)',455,640,'ANT_L U.FL');await add('J13','U.FL-R-SMT-1(10)',975,640,'ANT_R U.FL');
}
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});await eda.dmt_EditorControl.openDocument(page.uuid);
for(const d of ['J1','J2','J3','J4','J8','J9','J10','J11','J12','J13']){const r=await eda.sch_SourcePrimitiveComponent.get({...id,designator:d});out.parts[d]=r&&r.value;}
out.erc=await eda.sch_Drc.check(false,false,true);out.saved=await eda.sch_Document.save();return out;
