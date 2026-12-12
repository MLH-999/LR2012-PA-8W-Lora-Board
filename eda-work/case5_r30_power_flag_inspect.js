const projectId='5da3c7180c2b4eb09df36a0045f82e65',schematicName='SCH_Handheld_Mainboard';const out={};
for(const[pageName,pageUuid]of[['P5_MODULES','dd91f168753a1550'],['P3_MODPOWER','855a05dd6ee8baa9']]){
 const tab=await eda.dmt_EditorControl.openDocument(pageUuid);await eda.dmt_EditorControl.waitForDocumentReady(tab||pageUuid,30000);
 const comps=(await eda.sch_PrimitiveComponent.getAll())||[],wires=(await eda.sch_PrimitiveWire.getAll())||[];
 out[pageName]={flags:comps.filter(c=>c.componentType==='netflag').map(c=>({primitiveId:c.primitiveId,net:c.net,x:c.x,y:c.y,rotation:c.rotation})),wires:wires.map(w=>({primitiveId:w.primitiveId,line:w.line,net:w.net}))};
 if(pageName==='P5_MODULES'){out[pageName].parts={};for(const d of['J2','J9','C43','C44','C45','C46','C47','C48','C49','C50']){const r=await eda.sch_SourcePrimitiveComponent.get({projectId,schematicName,pageName,designator:d});out[pageName].parts[d]=r&&r.value;}}
}
return out;
