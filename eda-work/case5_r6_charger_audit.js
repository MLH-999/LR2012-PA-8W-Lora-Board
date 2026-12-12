const project = await eda.dmt_Project.getCurrentProjectInfo();
if (!project || project.uuid !== '5da3c7180c2b4eb09df36a0045f82e65') throw new Error('Unexpected project');
const tabId = await eda.dmt_EditorControl.openDocument('1643c4caa4ecc645');
await eda.dmt_EditorControl.waitForDocumentReady(tabId, 30000);
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs: 60000});
const erc = await eda.sch_Drc.check(false, false, true);
const file = await eda.sch_ManufactureData.getNetlistFile('case5_mainboard_charger_r6', 'Protel2');
return {erc, netlist: await file.text(), currentBoard: await eda.dmt_Board.getCurrentBoardInfo()};
