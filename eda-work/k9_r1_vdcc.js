const projectId = 'd68c5dab861e46ecb125114904b982b4';
const system = '0819f05c4eef4c71ace90d822a990e87';
const id = { projectId, schematicName: 'Schematic1', pageName: 'P21' };
const out = { writes: [], errors: [] };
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
    if (all.some(c => c.designator === 'FB1')) throw new Error('FB1 already exists on ' + page);
  }
  await open('87d3349289e30d13');
  out.addFB1 = check(await eda.sch_SourcePrimitiveComponent.add({ ...id, libraryUuid: system, name: 'BLM18PG121SN1D', x: 390, y: 150, designator: 'FB1', rotation: 0, properties: { Value: '120R@100MHz' } }), 'add FB1');
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  const fb = await eda.sch_SourcePrimitiveComponent.get({ ...id, designator: 'FB1' });
  if (!fb || !fb.ok) throw new Error('read FB1: ' + JSON.stringify(fb && fb.error));
  const pins = [...fb.value.pins].sort((a, b) => a.x - b.x);
  if (pins.length !== 2) throw new Error('FB1 pin count != 2');
  const left = pins[0], right = pins[1];
  out.fb1 = { primitiveId: fb.value.primitiveId, x: fb.value.x, y: fb.value.y, pins };

  check(await eda.sch_SourcePrimitiveComponent.removeNetFlag({ ...id, primitiveId: 'aceea881deef5840' }), 'remove old VDCC flag at pin12');
  check(await eda.sch_SourcePrimitiveComponent.addNetFlag({ ...id, type: 'Power', net: 'VDCC1', x: 300, y: 165, rotation: 180 }), 'add VDCC1 flag at pin12');
  const lx = left.x - 25, rx = right.x + 25;
  check(await eda.sch_SourcePrimitiveWire.add({ ...id, line: [lx, left.y, left.x, left.y] }), 'FB1 VDCC1 wire');
  check(await eda.sch_SourcePrimitiveWire.add({ ...id, line: [right.x, right.y, rx, right.y] }), 'FB1 VDCC wire');
  check(await eda.sch_SourcePrimitiveComponent.addNetFlag({ ...id, type: 'Power', net: 'VDCC1', x: lx, y: left.y, rotation: 180 }), 'FB1 VDCC1 flag');
  check(await eda.sch_SourcePrimitiveComponent.addNetFlag({ ...id, type: 'Power', net: 'VDCC', x: rx, y: right.y, rotation: 0 }), 'FB1 VDCC flag');
  out.writes.push({ leftFlag: [lx, left.y], rightFlag: [rx, right.y] });
} catch (e) { out.fatal = err(e); }

await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
await open('87d3349289e30d13');
out.readback = {
  parts: ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => c.designator === 'FB1' || (c.componentType === 'netflag' && String(c.net).startsWith('VDCC'))),
  wires: ((await eda.sch_PrimitiveWire.getAll()) || []).filter(w => w.net === 'VDCC' || w.net === 'VDCC1')
};
out.erc = await eda.sch_Drc.check(false, false, true);
const file = await eda.sch_ManufactureData.getNetlistFile('LR2012_k9_r1_vdcc', 'Protel2');
out.netlist = await file.text();
return out;
