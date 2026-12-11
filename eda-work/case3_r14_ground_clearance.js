const projectId = 'd68c5dab861e46ecb125114904b982b4';
const pageUuid = '8dffb45725eac925';
const id23 = { projectId, schematicName: 'Schematic1', pageName: 'P23' };
const out = { removedWires: [], removedFlags: [], added: [], errors: [] };
const err = e => { try { return JSON.stringify(e); } catch (_) { return String(e && e.message || e); } };
const check = (r, label) => { if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error)); return r; };
const items = [
  { name: 'C57', x: 300, pinY: 350, wireId: '663494d03cc58787' },
  { name: 'C58', x: 380, pinY: 350, wireId: '73439e8b92934e7e' },
  { name: 'L30', x: 460, pinY: 350, wireId: 'fe6f9f86a5f566ce' },
  { name: 'C69', x: 510, pinY: 355, wireId: 'b16e43801f9e77e1' }
];
try {
  const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || pageUuid, 30000);
  await new Promise(r => setTimeout(r, 800));
  const flags = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => c.componentType === 'netflag' && c.net === 'GND');
  for (const item of items) {
    const flag = flags.find(f => f.x === item.x && f.y === 330);
    if (!flag) throw new Error('Expected old GND flag not found for ' + item.name);
    out.removedWires.push(check(await eda.sch_SourcePrimitiveWire.remove({ ...id23, primitiveId: item.wireId }), 'remove old stub ' + item.name));
    out.removedFlags.push(check(await eda.sch_SourcePrimitiveComponent.removeNetFlag({ ...id23, primitiveId: flag.primitiveId }), 'remove old GND ' + item.name));
  }
  for (const item of items) {
    const line = [item.x, item.pinY, item.x, 345];
    const w = check(await eda.sch_SourcePrimitiveWire.add({ ...id23, line }), 'add short stub ' + item.name);
    const f = check(await eda.sch_SourcePrimitiveComponent.addNetFlag({ ...id23, type: 'Ground', net: 'GND', x: item.x, y: 345, rotation: 0 }), 'add raised GND ' + item.name);
    out.added.push({ name: item.name, line, wire: w, flag: f });
  }
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await new Promise(r => setTimeout(r, 1200));
  await eda.dmt_EditorControl.openDocument(pageUuid);
  out.readbackFlags = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => c.componentType === 'netflag' && c.net === 'GND' && items.some(i => i.x === c.x)).map(c => ({ primitiveId: c.primitiveId, x: c.x, y: c.y }));
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r14_ground_clearance', 'Protel2');
  out.netlist = await file.text();
  out.saved = await eda.sch_Document.save();
} catch (e) {
  out.fatal = err(e);
  try { await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (_) {}
}
return out;
