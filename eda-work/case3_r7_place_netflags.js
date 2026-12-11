const projectId = 'd68c5dab861e46ecb125114904b982b4';
const id23 = { projectId, schematicName: 'Schematic1', pageName: 'P23' };
const out = { flags: [], grounds: [], wires: [], errors: [] };
const err = e => { try { return JSON.stringify(e); } catch (_) { return String(e && e.message || e); } };
const check = (r, label) => { if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error)); return r; };
const flag = async (type, net, x, y, rotation) => {
  const r = check(await eda.sch_SourcePrimitiveComponent.addNetFlag({ ...id23, type, net, x, y, rotation }), net + ' flag');
  out.flags.push({ type, net, x, y, rotation, result: r });
};
const ground = async (pinX, pinY, flagY) => {
  const w = check(await eda.sch_SourcePrimitiveWire.add({ ...id23, line: [pinX, pinY, pinX, flagY] }), 'GND stub ' + pinX + ',' + pinY);
  out.wires.push({ line: [pinX, pinY, pinX, flagY], result: w });
  await flag('Ground', 'GND', pinX, flagY, 0);
};
try {
  const tab = await eda.dmt_EditorControl.openDocument('8dffb45725eac925');
  await eda.dmt_EditorControl.waitForDocumentReady(tab || '8dffb45725eac925', 30000);
  await new Promise(r => setTimeout(r, 800));
  await flag('Power', 'PA_OUT', 140, 400, 90);
  await flag('Power', 'PA2_OUT', 1030, 300, 270);
  await flag('Power', 'PA_EN', 150, 320, 90);
  await flag('Power', '7V2', 240, 650, 90);
  await flag('Power', '7V2_PA', 340, 650, 90);
  await flag('Power', 'PA2_VGG', 260, 320, 90);
  for (const g of [
    [300, 350, 330], [380, 350, 330], [460, 350, 330], [510, 355, 330],
    [710, 250, 230], [780, 250, 230], [910, 250, 230], [640, 235, 215],
    [400, 600, 580], [460, 600, 580], [520, 605, 580],
    [360, 285, 265], [410, 280, 260], [460, 285, 265],
    [300, 270, 250], [600, 455, 480]
  ]) await ground(...g);
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await new Promise(r => setTimeout(r, 1200));
  await eda.dmt_EditorControl.openDocument('8dffb45725eac925');
  out.readbackFlags = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => c.componentType === 'netflag').map(c => ({ primitiveId: c.primitiveId, net: c.net, x: c.x, y: c.y, rotation: c.rotation }));
  out.readbackWires = ((await eda.sch_PrimitiveWire.getAll()) || []).map(w => ({ primitiveId: w.primitiveId, line: w.line, net: w.net }));
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r7_place_netflags', 'Protel2');
  out.netlist = await file.text();
  out.saved = await eda.sch_Document.save();
} catch (e) {
  out.fatal = err(e);
  try { await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (_) {}
}
return out;
