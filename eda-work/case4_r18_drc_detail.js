const pcbUuid = 'd20fcd23e9f4b231';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('PCB未就绪');
await new Promise(r => setTimeout(r, 800));
const drc = await eda.pcb_Drc.check(true, false, true);
await eda.pcb_Document.zoomToBoardOutline();
return { pcbUuid, drc };
