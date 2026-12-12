const projectId='d68c5dab861e46ecb125114904b982b4',out={pages:{},closed:{}};
const pages=[['P22','8176075c0e165cd6'],['P23','8dffb45725eac925']];
out.saved=await eda.sch_Document.save();
for(const [name,uuid] of pages){const tab=await eda.dmt_EditorControl.openDocument(uuid);await eda.dmt_EditorControl.waitForDocumentReady(tab||uuid,30000);out.pages[name]={beforeParts:((await eda.sch_PrimitiveComponent.getAll())||[]).filter(c=>c.componentType==='part').length,beforeWires:((await eda.sch_PrimitiveWire.getAll())||[]).length};out.closed[name]=await eda.dmt_EditorControl.closeDocument(tab);}
await new Promise(r=>setTimeout(r,1500));
for(const [name,uuid] of pages){const tab=await eda.dmt_EditorControl.openDocument(uuid);await eda.dmt_EditorControl.waitForDocumentReady(tab||uuid,30000);await new Promise(r=>setTimeout(r,500));out.pages[name].afterParts=((await eda.sch_PrimitiveComponent.getAll())||[]).filter(c=>c.componentType==='part').length;out.pages[name].afterWires=((await eda.sch_PrimitiveWire.getAll())||[]).length;}
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});out.erc=await eda.sch_Drc.check(false,false,true);const f=await eda.sch_ManufactureData.getNetlistFile('repair_final_online_reopen','Protel2');out.netlist=await f.text();return out;
