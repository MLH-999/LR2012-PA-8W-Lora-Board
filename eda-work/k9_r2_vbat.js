const projectId = 'd68c5dab861e46ecb125114904b982b4';
const system = '0819f05c4eef4c71ace90d822a990e87';
const id = { projectId, schematicName: 'Schematic1', pageName: 'P21' };
const out = { added: {}, source: {}, errors: [] };
const err = e => String(e && e.message || e);
const check = (r, label) => { if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error)); return r; };
const open = async uuid => {
  const tab = await eda.dmt_EditorControl.openDocument(uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || uuid, 30000);
  await new Promise(r => setTimeout(r, 800));
};
const sourceGet = async designator => {
  const r = await eda.sch_SourcePrimitiveComponent.get({ ...id, designator });
  if (!r || !r.ok) throw new Error('get ' + designator + ': ' + JSON.stringify(r && r.error));
  return r.value;
};
const wire = async line => check(await eda.sch_SourcePrimitiveWire.add({ ...id, line }), 'wire ' + line.join(','));
const flag = async (type, net, x, y, rotation) => check(await eda.sch_SourcePrimitiveComponent.addNetFlag({ ...id, type, net, x, y, rotation }), net + ' flag ' + x + ',' + y);
try {
  for (const [page, uuid] of [['P21', '87d3349289e30d13'], ['P22', '8176075c0e165cd6']]) {
    await open(uuid);
    const all = (await eda.sch_PrimitiveComponent.getAll()) || [];
    for (const d of ['FB2', 'C52', 'C53']) if (all.some(c => c.designator === d)) throw new Error(d + ' already exists on ' + page);
  }
  await open('87d3349289e30d13');
  for (const [designator, name, value, x, y, rotation] of [
    ['FB2', 'BLM18PG121SN1D', '120R@100MHz', 560, 150, 0],
    ['C52', 'CGA2B2C0G1H471J050BD', '470pF', 530, 230, 90],
    ['C53', 'GRM155R61A475KEAAD', '4.7uF', 600, 230, 90]
  ]) {
    out.added[designator] = check(await eda.sch_SourcePrimitiveComponent.add({ ...id, libraryUuid: system, name, x, y, designator, rotation, properties: { Value: value } }), 'add ' + designator);
  }
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  for (const d of ['FB2', 'C52', 'C53']) {
    const c = await sourceGet(d);
    out.source[d] = { primitiveId: c.primitiveId, x: c.x, y: c.y, pins: c.pins };
  }
  const fbPins = [...out.source.FB2.pins].sort((a, b) => a.x - b.x);
  if (fbPins.length !== 2) throw new Error('FB2 pin count != 2');
  const left = fbPins[0], right = fbPins[1];
  await wire([left.x - 25, left.y, left.x, left.y]);
  await flag('Power', 'P3V3', left.x - 25, left.y, 180);
  await wire([right.x, right.y, right.x + 25, right.y]);
  await flag('Power', 'VBAT', right.x + 25, right.y, 0);

  for (const d of ['C52', 'C53']) {
    const pins = out.source[d].pins;
    const p1 = pins.find(p => p.pinNumber === '1'), p2 = pins.find(p => p.pinNumber === '2');
    if (!p1 || !p2) throw new Error(d + ' pins missing');
    await wire([p1.x, p1.y - 20, p1.x, p1.y]);
    await flag('Power', 'VBAT', p1.x, p1.y - 20, 180);
    await wire([p2.x, p2.y, p2.x, p2.y + 20]);
    await flag('Ground', 'GND', p2.x, p2.y + 20, 0);
  }

  const oldWire = ((await eda.sch_PrimitiveWire.getAll()) || []).find(w => w.primitiveId === '45114c3fca90b40d');
  const oldFlag = ((await eda.sch_PrimitiveComponent.getAll()) || []).find(c => c.primitiveId === 'de68742b437a726c' && c.net === 'P3V3');
  if (!oldWire || !oldFlag) throw new Error('Original U3-17 P3V3 wire/flag not found; refusing unknown rewrite');
  check(await eda.sch_SourcePrimitiveWire.remove({ ...id, primitiveId: oldWire.primitiveId }), 'remove old U3-17 wire');
  check(await eda.sch_SourcePrimitiveComponent.removeNetFlag({ ...id, primitiveId: oldFlag.primitiveId }), 'remove old U3-17 P3V3 flag');
  await wire([455, 400, 500, 400]);
  await flag('Power', 'VBAT', 500, 400, 0);
} catch (e) { out.fatal = err(e); }

await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
await open('87d3349289e30d13');
out.readback = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => ['FB2', 'C52', 'C53'].includes(c.designator) || (c.componentType === 'netflag' && ['VBAT', 'P3V3'].includes(c.net)));
out.erc = await eda.sch_Drc.check(false, false, true);
const file = await eda.sch_ManufactureData.getNetlistFile('LR2012_k9_r2_vbat', 'Protel2');
out.netlist = await file.text();
return out;
