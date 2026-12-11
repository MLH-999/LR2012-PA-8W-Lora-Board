const projectId = 'd68c5dab861e46ecb125114904b982b4';
const system = '0819f05c4eef4c71ace90d822a990e87';
const symbolUuid = '43c7ab199c904bfda458b96efec0dd91';
const out = { created: {}, readback: {}, errors: [] };
const err = e => String(e && e.message || e);
try {
  for (const item of [
    { key: 'L31', name: 'AIR_COIL_4T_ID1.2_D0.4', footprintUuid: '2d846d77090efcf9', description: 'Hand-wound enameled wire: D0.4mm, inside diameter 1.2mm, 4 turns; HTL7G06S009P 7.2V reference L2' },
    { key: 'L32', name: 'AIR_COIL_8T_ID1.5_D0.8', footprintUuid: '43deebf5f88b20c3', description: 'User-approved thicker hand-wound enameled wire: D0.8mm, inside diameter 1.5mm, 8 turns; matching retune and thermal test required' }
  ]) {
    const found = await eda.lib_Device.search(item.name, projectId, undefined, undefined, 20, 1);
    if ((found || []).some(d => d.name === item.name)) throw new Error('Device already exists: ' + item.name);
    const uuid = await eda.lib_Device.create(projectId, item.name, [], {
      symbol: { uuid: symbolUuid, libraryUuid: system },
      footprint: { uuid: item.footprintUuid, libraryUuid: projectId }
    }, item.description, { designator: 'L', addIntoBom: true, addIntoPcb: true });
    if (!uuid) throw new Error('create device returned undefined: ' + item.name);
    out.created[item.key] = { uuid, name: item.name };
    const d = await eda.lib_Device.get(uuid, projectId);
    out.readback[item.key] = d;
    if (!d) throw new Error('Device readback failed: ' + item.name);
  }
  const tab = await eda.dmt_EditorControl.openDocument('8dffb45725eac925');
  await eda.dmt_EditorControl.waitForDocumentReady(tab || '8dffb45725eac925', 30000);
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r5b_create_coil_devices', 'Protel2');
  out.netlist = await file.text();
  out.saved = await eda.sch_Document.save();
} catch (e) {
  out.fatal = err(e);
}
return out;
