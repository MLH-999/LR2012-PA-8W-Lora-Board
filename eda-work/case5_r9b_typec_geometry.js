const project = await eda.dmt_Project.getCurrentProjectInfo();
if (!project || project.uuid !== '5da3c7180c2b4eb09df36a0045f82e65') throw new Error('Unexpected project');
const tabId = await eda.dmt_EditorControl.openDocument('1643c4caa4ecc645');
await eda.dmt_EditorControl.waitForDocumentReady(tabId, 30000);
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
const wires = (await eda.sch_PrimitiveWire.getAll()) || [];
const components = (await eda.sch_PrimitiveComponent.getAll()) || [];
return {wireCount:wires.length,wires,netflags:components.filter(c=>c.componentType==='netflag'||c.primitiveType==='NetFlag').map(c=>({primitiveId:c.primitiveId,net:c.net,x:c.x,y:c.y,rotation:c.rotation,componentType:c.componentType,primitiveType:c.primitiveType}))};
