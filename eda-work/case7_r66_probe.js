// 探测主板工程：列出全部原理图页 + 查找是否已有PCB文档
const out = { infos: null, pcbUuid: null, pcbInfo: null };
try {
  const infos = await eda.dmt_Schematic.getAllSchematicsInfo();
  out.schematics = (infos || []).map(s => ({ uuid: s.uuid, name: s.name, pages: (s.page||[]).map(p=>p.name+':'+p.uuid) }));
} catch (e) { out.schErr = String(e); }
try { out.project = await eda.dmt_Project.getCurrentProjectInfo(); } catch (e) { out.projErr = String(e); }
try { out.pcbInfo = await eda.dmt_Pcb.getCurrentPcbInfo(); } catch (e) { out.pcbErr = String(e); }
try {
  if (eda.dmt_Pcb && eda.dmt_Pcb.getAllPcbInfo) out.allPcb = await eda.dmt_Pcb.getAllPcbInfo();
} catch (e) { out.allPcbErr = String(e); }
return out;
