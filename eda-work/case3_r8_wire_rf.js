const projectId = 'd68c5dab861e46ecb125114904b982b4';
const id23 = { projectId, schematicName: 'Schematic1', pageName: 'P23' };
const out = { wires: [], errors: [] };
const err = e => { try { return JSON.stringify(e); } catch (_) { return String(e && e.message || e); } };
const check = (r, label) => { if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error)); return r; };
const wire = async line => {
  const r = check(await eda.sch_SourcePrimitiveWire.add({ ...id23, line }), 'wire ' + line.join(','));
  out.wires.push({ line, result: r });
};
try {
  const tab = await eda.dmt_EditorControl.openDocument('8dffb45725eac925');
  await eda.dmt_EditorControl.waitForDocumentReady(tab || '8dffb45725eac925', 30000);
  await new Promise(r => setTimeout(r, 800));
  for (const line of [
    [140, 400, 185, 400],
    [215, 400, 300, 400],
    [300, 400, 380, 400],
    [380, 400, 460, 400],
    [460, 400, 510, 400],
    [510, 400, 540, 400, 545, 400],
    [300, 390, 300, 400],
    [380, 390, 380, 400],
    [460, 390, 460, 400],
    [510, 385, 510, 400],
    [540, 360, 540, 400],
    [600, 345, 600, 300, 640, 300],
    [640, 300, 710, 300],
    [710, 300, 780, 300],
    [780, 300, 830, 300],
    [870, 300, 910, 300],
    [910, 300, 965, 300],
    [995, 300, 1030, 300],
    [640, 265, 640, 300],
    [710, 290, 710, 300],
    [780, 290, 780, 300],
    [910, 290, 910, 300]
  ]) await wire(line);
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await new Promise(r => setTimeout(r, 1200));
  await eda.dmt_EditorControl.openDocument('8dffb45725eac925');
  out.readbackWires = ((await eda.sch_PrimitiveWire.getAll()) || []).map(w => ({ primitiveId: w.primitiveId, line: w.line, net: w.net }));
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r8_wire_rf', 'Protel2');
  out.netlist = await file.text();
  out.saved = await eda.sch_Document.save();
} catch (e) {
  out.fatal = err(e);
  try { await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (_) {}
}
return out;
