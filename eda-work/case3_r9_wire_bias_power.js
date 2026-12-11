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
    [150, 320, 200, 320],
    [240, 320, 260, 320],
    [260, 320, 300, 320],
    [300, 320, 360, 320],
    [360, 320, 410, 320],
    [410, 320, 460, 320],
    [460, 320, 540, 320],
    [300, 310, 300, 320],
    [360, 315, 360, 320],
    [460, 315, 460, 320],
    [240, 650, 280, 650],
    [320, 650, 340, 650],
    [340, 650, 400, 650],
    [400, 650, 460, 650],
    [460, 650, 520, 650],
    [520, 650, 580, 650],
    [400, 640, 400, 650],
    [460, 640, 460, 650],
    [520, 635, 520, 650],
    [620, 650, 640, 650, 640, 300]
  ]) await wire(line);
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await new Promise(r => setTimeout(r, 1200));
  await eda.dmt_EditorControl.openDocument('8dffb45725eac925');
  out.readbackWires = ((await eda.sch_PrimitiveWire.getAll()) || []).map(w => ({ primitiveId: w.primitiveId, line: w.line, net: w.net }));
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r9_wire_bias_power', 'Protel2');
  out.netlist = await file.text();
  out.saved = await eda.sch_Document.save();
} catch (e) {
  out.fatal = err(e);
  try { await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (_) {}
}
return out;
