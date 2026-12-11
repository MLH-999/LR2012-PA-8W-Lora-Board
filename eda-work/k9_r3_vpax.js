const projectId = 'd68c5dab861e46ecb125114904b982b4';
const system = '0819f05c4eef4c71ace90d822a990e87';
const id = { projectId, schematicName: 'Schematic1', pageName: 'P21' };
const out = { added: {}, source: {} };
const err = e => String(e && e.message || e);
const check = (r, label) => { if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error)); return r; };
const open = async uuid => {
  const tab = await eda.dmt_EditorControl.openDocument(uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || uuid, 30000);
  await new Promise(r => setTimeout(r, 800));
};
try {
  for (const [page, uuid] of [['P21', '87d3349289e30d13'], ['P22', '8176075c0e165cd6']]) {
    await open(uuid);
    const all = (await eda.sch_PrimitiveComponent.getAll()) || [];
    for (const d of ['C54', 'C55']) if (all.some(c => c.designator === d)) throw new Error(d + ' already exists on ' + page);
  }
  await open('87d3349289e30d13');
  for (const [designator, name, value, x] of [
    ['C54', 'CGA2B2C0G1H101J050BD', '100pF', 680],
    ['C55', 'CGA2B2C0G1H102J050BD', '1nF', 750]
  ]) {
    out.added[designator] = check(await eda.sch_SourcePrimitiveComponent.add({ ...id, libraryUuid: system, name, x, y: 230, designator, rotation: 90, properties: { Value: value } }), 'add ' + designator);
  }
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  for (const designator of ['C54', 'C55']) {
    const r = await eda.sch_SourcePrimitiveComponent.get({ ...id, designator });
    if (!r || !r.ok) throw new Error('get ' + designator + ': ' + JSON.stringify(r && r.error));
    const c = r.value;
    out.source[designator] = { primitiveId: c.primitiveId, x: c.x, y: c.y, pins: c.pins };
    const p1 = c.pins.find(p => p.pinNumber === '1'), p2 = c.pins.find(p => p.pinNumber === '2');
    if (!p1 || !p2) throw new Error(designator + ' pins missing');
    check(await eda.sch_SourcePrimitiveWire.add({ ...id, line: [p1.x, p1.y - 20, p1.x, p1.y] }), designator + ' VPAX wire');
    check(await eda.sch_SourcePrimitiveComponent.addNetFlag({ ...id, type: 'Power', net: 'VPAX', x: p1.x, y: p1.y - 20, rotation: 180 }), designator + ' VPAX flag');
    check(await eda.sch_SourcePrimitiveWire.add({ ...id, line: [p2.x, p2.y, p2.x, p2.y + 20] }), designator + ' GND wire');
    check(await eda.sch_SourcePrimitiveComponent.addNetFlag({ ...id, type: 'Ground', net: 'GND', x: p2.x, y: p2.y + 20, rotation: 0 }), designator + ' GND flag');
  }
} catch (e) { out.fatal = err(e); }
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
await open('87d3349289e30d13');
out.readback = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => ['C54', 'C55'].includes(c.designator) || (c.componentType === 'netflag' && c.net === 'VPAX'));
out.erc = await eda.sch_Drc.check(false, false, true);
const file = await eda.sch_ManufactureData.getNetlistFile('LR2012_k9_r3_vpax', 'Protel2');
out.netlist = await file.text();
return out;
