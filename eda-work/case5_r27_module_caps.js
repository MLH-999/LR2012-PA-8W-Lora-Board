const projectId='5da3c7180c2b4eb09df36a0045f82e65',schematicName='SCH_Handheld_Mainboard',pageName='P5_MODULES',pageUuid='dd91f168753a1550',SYS='0819f05c4eef4c71ace90d822a990e87';const id={projectId,schematicName,pageName},out={placed:[]};
const project=await eda.dmt_Project.getCurrentProjectInfo();if(!project||project.uuid!==projectId)throw new Error('Unexpected project');const tab=await eda.dmt_EditorControl.openDocument(pageUuid);await eda.dmt_EditorControl.waitForDocumentReady(tab||pageUuid,30000);
for(const[d,x,y,v]of[
 ['C43',430,280,'10uF/16V'],['C44',510,280,'100nF/50V'],['C45',430,470,'10uF/16V'],['C46',510,470,'100nF/50V'],
 ['C47',950,280,'10uF/16V'],['C48',1030,280,'100nF/50V'],['C49',950,470,'10uF/16V'],['C50',1030,470,'100nF/50V']]){
 const old=await eda.sch_SourcePrimitiveComponent.get({...id,designator:d});if(old&&old.value)continue;
 const r=await eda.sch_SourcePrimitiveComponent.add({...id,libraryUuid:SYS,name:'CAP_0805',x,y,designator:d,rotation:0,properties:{Value:v}});if(r&&r.ok===false)throw new Error('add '+d+' '+JSON.stringify(r.error));out.placed.push(d);
}
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});await eda.dmt_EditorControl.openDocument(pageUuid);out.erc=await eda.sch_Drc.check(false,false,true);out.saved=await eda.sch_Document.save();return out;
