const projectId='5da3c7180c2b4eb09df36a0045f82e65',schematicUuid='c59b414f8abbd8a4';
const out={search:{}};
const project=await eda.dmt_Project.getCurrentProjectInfo();if(!project||project.uuid!==projectId)throw new Error('Unexpected project');
let info=await eda.dmt_Schematic.getSchematicInfo(schematicUuid);let page=(info.page||[]).find(p=>p.name==='P2_POWER');
if(!page){const uuid=await eda.dmt_Schematic.createSchematicPage(schematicUuid);if(!uuid)throw new Error('create page failed');await eda.dmt_Project.waitForReady();await eda.dmt_Schematic.modifySchematicPageName(uuid,'P2_POWER');await eda.dmt_Project.waitForReady();info=await eda.dmt_Schematic.getSchematicInfo(schematicUuid);page=(info.page||[]).find(p=>p.uuid===uuid);}
if(!page)throw new Error('P2_POWER not found');out.page=page;
const tab=await eda.dmt_EditorControl.openDocument(page.uuid);await eda.dmt_EditorControl.waitForDocumentReady(tab||page.uuid,30000);
for(const q of ['SWPA5040S6R8MT','SWPA5040S4R7MT','6.8uH 4A','4.7uH 3A','CAP_0805','CAP_1206','SMAJ15A','1206 3A 保险丝'])out.search[q]=await eda.lib_Device.search(q,undefined,undefined,undefined,8,1);
out.parts=(await eda.sch_PrimitiveComponent.getAll())||[];out.saved=await eda.sch_Document.save();return out;
