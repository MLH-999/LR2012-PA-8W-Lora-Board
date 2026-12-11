const project = await eda.dmt_Project.getCurrentProjectInfo();
const boards = await eda.dmt_Board.getAllBoardsInfo();
const pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
const schematics = await eda.dmt_Schematic.getAllSchematicsInfo();
let currentPcb = null;
try { currentPcb = await eda.dmt_Pcb.getCurrentPcbInfo(); } catch (e) { currentPcb = { error: String(e) }; }
return {
  project,
  boards,
  pcbs,
  schematics: schematics.map(s => ({
    uuid: s.uuid,
    name: s.name,
    pages: (s.page || []).map(p => ({ uuid: p.uuid, name: p.name }))
  })),
  currentPcb
};
