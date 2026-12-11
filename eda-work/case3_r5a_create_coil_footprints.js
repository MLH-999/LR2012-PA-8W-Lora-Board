const projectId = 'd68c5dab861e46ecb125114904b982b4';
const base = 'C:/Users/Administrator/Documents/Kimi/Workspaces/LR2012+PA（8W）+参赛/LR2012-PA-8W-Lora-Board/eda-work/';
const out = { created: {}, updated: {}, readback: {}, errors: [] };
const err = e => String(e && e.message || e);
const readText = async path => {
  const file = await eda.sys_FileSystem.readFileFromFileSystem(path);
  return await new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = reject;
    reader.readAsText(file);
  });
};
try {
  const project = await eda.dmt_Project.getCurrentProjectInfo();
  if (!project || project.uuid !== projectId) throw new Error('Unexpected project');
  for (const item of [
    { key: 'L31', name: 'AIR-COIL-SMD_4T-ID1.2-D0.4-P5.0', file: 'case3_coil_l31_source.txt', description: 'HTL7G06S009P 7.2V reference L2; hand-wound 0.4mm wire, ID1.2mm, 4 turns; initial two-pad SMD land, pitch 5.0mm' },
    { key: 'L32', name: 'AIR-COIL-SMD_8T-ID1.5-D0.8-P10.0', file: 'case3_coil_l32_source.txt', description: 'User-approved thicker 0.8mm wire, ID1.5mm, 8 turns; initial two-pad SMD land, pitch 10.0mm; retune and thermal verification required' }
  ]) {
    const source = await readText(base + item.file);
    const uuid = await eda.lib_Footprint.create(projectId, item.name, [], item.description);
    if (!uuid) throw new Error('create footprint returned undefined: ' + item.name);
    out.created[item.key] = { uuid, name: item.name };
    const tab = await eda.lib_Footprint.openInEditor(uuid, projectId);
    await eda.dmt_EditorControl.waitForDocumentReady(tab || uuid, 30000);
    await new Promise(r => setTimeout(r, 1200));
    const updated = await eda.lib_Footprint.updateDocumentSource(uuid, projectId, source);
    out.updated[item.key] = updated;
    if (!updated) throw new Error('updateDocumentSource failed: ' + item.name);
    await new Promise(r => setTimeout(r, 2500));
    const back = await eda.lib_Footprint.getDocumentSource(uuid, projectId);
    const geometry = await eda.lib_Footprint.getGeometry(uuid, projectId);
    out.readback[item.key] = {
      sourceLength: back ? String(back).length : 0,
      padCount: (String(back || '').match(/"type":"PAD"/g) || []).length,
      titlePresent: String(back || '').includes(item.name),
      geometry
    };
    if (!back || !String(back).includes(item.name) || (String(back).match(/"type":"PAD"/g) || []).length !== 2) {
      throw new Error('Footprint readback mismatch: ' + item.name);
    }
    if (tab) await eda.dmt_EditorControl.closeDocument(tab);
  }
  const tab = await eda.dmt_EditorControl.openDocument('8dffb45725eac925');
  await eda.dmt_EditorControl.waitForDocumentReady(tab || '8dffb45725eac925', 30000);
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r5a_create_coil_footprints', 'Protel2');
  out.netlist = await file.text();
  out.saved = await eda.sch_Document.save();
} catch (e) {
  out.fatal = err(e);
}
return out;
