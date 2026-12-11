const projectId = 'd68c5dab861e46ecb125114904b982b4';
const pageUuid = '8dffb45725eac925';
const id23 = { projectId, schematicName: 'Schematic1', pageName: 'P23' };
const out = { removed: {}, added: {}, readback: {}, checks: {}, errors: [] };
const err = e => { try { return JSON.stringify(e); } catch (_) { return String(e && e.message || e); } };
const check = (r, label) => { if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error)); return r; };
const open = async () => {
  const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || pageUuid, 30000);
  await new Promise(r => setTimeout(r, 1000));
};
try {
  await open();
  const oldL30 = check(await eda.sch_SourcePrimitiveComponent.get({ ...id23, designator: 'L30' }), 'get old L30').value;
  if (oldL30.x !== 460 || oldL30.y !== 370 || oldL30.rotation !== 90) throw new Error('Unexpected old L30 geometry');
  const oldFlags = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => c.componentType === 'netflag' && c.net === 'GND');
  const oldGround = oldFlags.find(f => f.x === 460 && f.y === 345);
  if (!oldGround) throw new Error('Old L30 GND flag not found');
  out.removed.oldInputWire = check(await eda.sch_SourcePrimitiveWire.remove({ ...id23, primitiveId: '8693bb96bdc7410f' }), 'remove old combined input wire');
  out.removed.oldGroundWire = check(await eda.sch_SourcePrimitiveWire.remove({ ...id23, primitiveId: '49f26acfd726b91e' }), 'remove old L30 ground wire');
  out.removed.oldGround = check(await eda.sch_SourcePrimitiveComponent.removeNetFlag({ ...id23, primitiveId: oldGround.primitiveId }), 'remove old L30 GND');
  out.removed.L30 = check(await eda.sch_SourcePrimitiveComponent.remove({ ...id23, primitiveId: oldL30.primitiveId }), 'remove old vertical L30');
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open();

  out.added.L30 = check(await eda.sch_SourcePrimitiveComponent.add({
    ...id23, libraryUuid: projectId, name: 'LQW18AN5N6D00D', x: 460, y: 400,
    designator: 'L30', rotation: 0, mirror: false, properties: { Value: '5.6nH' }
  }), 'add horizontal series L30');
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open();
  const l30 = check(await eda.sch_SourcePrimitiveComponent.get({ ...id23, designator: 'L30' }), 'read new L30').value;
  if (l30.pins.length !== 2 || l30.pins.some(p => p.y !== 400)) throw new Error('L30 is not horizontal: ' + JSON.stringify(l30.pins));
  const left = l30.pins.reduce((a, b) => a.x < b.x ? a : b);
  const right = l30.pins.reduce((a, b) => a.x > b.x ? a : b);
  out.readback.L30 = l30;

  const inputLine = [215,400,300,400,300,390,300,400,380,400,380,390,380,400,left.x,left.y];
  const gateLine = [right.x,right.y,510,400,510,385,510,400,540,400,540,360,540,400,545,400];
  out.added.inputWire = check(await eda.sch_SourcePrimitiveWire.add({ ...id23, line: inputLine }), 'add C56/C57/C58 to L30 input wire');
  out.added.gateWire = check(await eda.sch_SourcePrimitiveWire.add({ ...id23, line: gateLine }), 'add L30 to gate/R30/C69 wire');
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open();

  const comps = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => c.designator === 'L30');
  if (comps.length !== 1 || !comps[0].footprint || !comps[0].footprint.uuid) throw new Error('L30 footprint binding missing');
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const valueAttr = attrs.find(a => a.parentPrimitiveId === comps[0].primitiveId && a.key === 'Value');
  const designatorAttr = attrs.find(a => a.parentPrimitiveId === comps[0].primitiveId && a.key === 'Designator');
  const nameAttr = attrs.find(a => a.parentPrimitiveId === comps[0].primitiveId && a.key === 'Name');
  if (valueAttr) await eda.sch_PrimitiveAttribute.modify(valueAttr.primitiveId, { value: '5.6nH', x: 460, y: 375, valueVisible: true, keyVisible: false });
  if (designatorAttr) await eda.sch_PrimitiveAttribute.modify(designatorAttr.primitiveId, { value: 'L30', x: 460, y: 420, valueVisible: true, keyVisible: false });
  if (nameAttr) await eda.sch_PrimitiveAttribute.modify(nameAttr.primitiveId, { valueVisible: false, keyVisible: false });
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open();

  out.readback.canvasL30 = ((await eda.sch_PrimitiveComponent.getAll()) || []).find(c => c.designator === 'L30');
  out.readback.wires = ((await eda.sch_PrimitiveWire.getAll()) || []).map(w => ({ primitiveId: w.primitiveId, line: w.line, net: w.net }));
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r20_l30_series', 'Protel2');
  out.netlist = await file.text();
  out.saved = await eda.sch_Document.save();
  out.persist = check(await eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs: 60000 }), 'persist');
} catch (e) {
  out.fatal = err(e);
  try { await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (_) {}
}
return out;
