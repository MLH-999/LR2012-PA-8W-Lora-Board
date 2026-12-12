const expectedProject = '5da3c7180c2b4eb09df36a0045f82e65';
const project = await eda.dmt_Project.getCurrentProjectInfo();
if (!project || project.uuid !== expectedProject) throw new Error('Unexpected project');
const targetBoard = 'Handheld_Mainboard';
const before = await eda.dmt_Board.getAllBoardsInfo();
if (before.some(b => b.name === targetBoard)) throw new Error('Target board already exists; refusing duplicate');
const copiedUuid = await eda.dmt_Schematic.copySchematic('04e50dec2f115485');
if (!copiedUuid) throw new Error('copySchematic failed');
await eda.dmt_Project.waitForReady();
let info = await eda.dmt_Schematic.getSchematicInfo(copiedUuid);
let createdBoard = info.parentBoardName;
if (!createdBoard) {
  createdBoard = await eda.dmt_Board.createBoard(copiedUuid);
  if (!createdBoard) throw new Error('createBoard failed');
  await eda.dmt_Project.waitForReady();
}
if (createdBoard !== targetBoard) {
  if (!(await eda.dmt_Board.modifyBoardName(createdBoard, targetBoard))) throw new Error('Board rename failed: ' + createdBoard);
  await eda.dmt_Project.waitForReady();
}
info = await eda.dmt_Schematic.getSchematicInfo(copiedUuid);
if (!info || !info.page || info.page.length !== 1) throw new Error('Copied schematic readback failed');
const tabId = await eda.dmt_EditorControl.openDocument(info.page[0].uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tabId, 30000);
if (!(await eda.dmt_Schematic.modifySchematicName(copiedUuid, 'SCH_Handheld_Mainboard'))) throw new Error('Schematic rename failed');
await eda.dmt_Project.waitForReady();
if (!(await eda.dmt_Schematic.modifySchematicPageName(info.page[0].uuid, 'P1_CHARGER'))) throw new Error('Page rename failed');
await eda.dmt_Project.waitForReady();
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs: 60000});
return {
  projectUuid: expectedProject,
  copiedUuid,
  board: await eda.dmt_Board.getBoardInfo(targetBoard),
  schematic: await eda.dmt_Schematic.getSchematicInfo(copiedUuid),
  allBoards: (await eda.dmt_Board.getAllBoardsInfo()).map(b => b.name),
};
