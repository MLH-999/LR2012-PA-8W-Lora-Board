const projectId = 'd68c5dab861e46ecb125114904b982b4';
const system = '0819f05c4eef4c71ace90d822a990e87';
const id = { projectId, schematicName: 'Schematic1', pageName: 'P21' };
const out = { removed: {}, added: {}, source: {}, values: [], errors: [] };
const err = e => String(e && e.message || e);
const check = (r, label) => { if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error)); return r; };
const open = async uuid => {
  const tab = await eda.dmt_EditorControl.openDocument(uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || uuid, 30000);
  await new Promise(r => setTimeout(r, 700));
};
const sourceGet = async designator => {
  const r = await eda.sch_SourcePrimitiveComponent.get({ ...id, designator });
  if (!r || !r.ok) throw new Error('get ' + designator + ': ' + JSON.stringify(r && r.error));
  return r.value;
};
const wire = async line => check(await eda.sch_SourcePrimitiveWire.add({ ...id, line }), 'wire ' + line.join(','));
const flag = async (type, net, x, y, rotation) => check(await eda.sch_SourcePrimitiveComponent.addNetFlag({ ...id, type, net, x, y, rotation }), net + ' flag ' + x + ',' + y);
try {
  const project = await eda.dmt_Project.getCurrentProjectInfo();
  if (!project || project.uuid !== projectId) throw new Error('Unexpected project: ' + JSON.stringify(project));
  for (const [page, uuid] of [['P21', '87d3349289e30d13'], ['P22', '8176075c0e165cd6']]) {
    await open(uuid);
    const all = (await eda.sch_PrimitiveComponent.getAll()) || [];
    if (all.some(c => c.designator === 'FB3')) throw new Error('FB3 already exists on ' + page);
  }
  await open('87d3349289e30d13');
  for (const primitiveId of ['b15b82f14d8bf5b7', '33b8c4659fc8a4b5', 'c145f150f2d8897e', '973b378334e5b105']) {
    out.removed[primitiveId] = check(await eda.sch_SourcePrimitiveWire.remove({ ...id, primitiveId }), 'remove cap wire ' + primitiveId);
  }
  for (const primitiveId of ['c09df027861313fe', 'f08158ae39887cd9', '67b6732f4bffa8e9']) {
    out.removed[primitiveId] = check(await eda.sch_SourcePrimitiveComponent.removeNetFlag({ ...id, primitiveId }), 'remove old VPAX flag ' + primitiveId);
  }
  for (const designator of ['C54', 'C55']) {
    const c = await sourceGet(designator);
    out.removed[designator] = check(await eda.sch_SourcePrimitiveComponent.remove({ ...id, primitiveId: c.primitiveId }), 'remove ' + designator);
  }
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open('87d3349289e30d13');
  for (const [designator, x] of [['C54', 680], ['C55', 750]]) {
    out.added[designator] = check(await eda.sch_SourcePrimitiveComponent.add({
      ...id, libraryUuid: system, name: 'CL05A225MQ5NSNC', x, y: 230, designator, rotation: 90,
      properties: { Value: '2.2uF' }
    }), 'add ' + designator);
  }
  out.added.FB3 = check(await eda.sch_SourcePrimitiveComponent.add({
    ...id, libraryUuid: system, name: 'BLM18PG121SN1D', x: 850, y: 150, designator: 'FB3', rotation: 0,
    properties: { Value: '120R@100MHz' }
  }), 'add FB3');
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  for (const d of ['C54', 'C55', 'FB3']) {
    const c = await sourceGet(d);
    out.source[d] = { primitiveId: c.primitiveId, x: c.x, y: c.y, rotation: c.rotation, properties: c.properties, pins: c.pins };
  }
  await flag('Power', 'VPAX1', 320, 195, 180);
  for (const [designator, net] of [['C54', 'VPAX1'], ['C55', 'VPAX']]) {
    const c = out.source[designator];
    const p1 = c.pins.find(p => p.pinNumber === '1'), p2 = c.pins.find(p => p.pinNumber === '2');
    if (!p1 || !p2) throw new Error(designator + ' pins missing');
    await wire([p1.x, p1.y - 20, p1.x, p1.y]);
    await flag('Power', net, p1.x, p1.y - 20, 180);
    await wire([p2.x, p2.y, p2.x, p2.y + 20]);
    await flag('Ground', 'GND', p2.x, p2.y + 20, 0);
  }
  const fbPins = [...out.source.FB3.pins].sort((a, b) => a.x - b.x);
  if (fbPins.length !== 2) throw new Error('FB3 pin count != 2');
  const left = fbPins[0], right = fbPins[1];
  await wire([left.x - 25, left.y, left.x, left.y]);
  await flag('Power', 'VPAX1', left.x - 25, left.y, 180);
  await wire([right.x, right.y, right.x + 25, right.y]);
  await flag('Power', 'VPAX', right.x + 25, right.y, 0);
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open('87d3349289e30d13');
  const comps = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  for (const designator of ['C54', 'C55']) {
    const c = comps.find(x => x.componentType === 'part' && x.designator === designator);
    const a = c && attrs.find(x => x.parentPrimitiveId === c.primitiveId && x.key === 'Value');
    if (!a) throw new Error(designator + ' Value attribute missing');
    await eda.sch_PrimitiveAttribute.modify(a.primitiveId, { valueVisible: true, keyVisible: false });
  }
} catch (e) { out.fatal = err(e); }
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
await open('87d3349289e30d13');
const readback = (await eda.sch_PrimitiveComponent.getAll()) || [];
const readAttrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
out.readback = readback.filter(c => ['C54', 'C55', 'FB3'].includes(c.designator) || (c.componentType === 'netflag' && ['VPAX', 'VPAX1'].includes(c.net)));
for (const designator of ['C54', 'C55']) {
  const c = readback.find(x => x.componentType === 'part' && x.designator === designator);
  const a = c && readAttrs.find(x => x.parentPrimitiveId === c.primitiveId && x.key === 'Value');
  out.values.push({ designator, value: a && a.value, valueVisible: a && a.valueVisible, keyVisible: a && a.keyVisible });
}
out.erc = await eda.sch_Drc.check(false, false, true);
const file = await eda.sch_ManufactureData.getNetlistFile('LR2012_k10_vpax_fixed', 'Protel2');
out.netlist = await file.text();
out.saved = await eda.sch_Document.save();
return out;
