const projectId = 'd68c5dab861e46ecb125114904b982b4';
const pageUuid = '8dffb45725eac925';
const id23 = { projectId, schematicName: 'Schematic1', pageName: 'P23' };
const out = { removed: {}, added: {}, errors: [] };
const err = e => { try { return JSON.stringify(e); } catch (_) { return String(e && e.message || e); } };
const check = (r, label) => { if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error)); return r; };
const open = async () => {
  const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || pageUuid, 30000);
  await new Promise(r => setTimeout(r, 900));
};
try {
  await open();
  const flags = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => c.componentType === 'netflag' && c.net === 'GND');
  const oldFlag = flags.find(f => f.x === 530 && f.y === 200);
  if (!oldFlag) throw new Error('Old C68 GND flag not found');
  out.removed.C68_GND_WIRE = check(await eda.sch_SourcePrimitiveWire.remove({ ...id23, primitiveId: '0fc452472fe5c519' }), 'remove C68 ground wire');
  out.removed.C68_GND = check(await eda.sch_SourcePrimitiveComponent.removeNetFlag({ ...id23, primitiveId: oldFlag.primitiveId }), 'remove C68 ground');
  out.removed.PA2_VGG_WIRE = check(await eda.sch_SourcePrimitiveWire.remove({ ...id23, primitiveId: '04ccef83a0fd2b53' }), 'remove PA2_VGG wire');
  const old = check(await eda.sch_SourcePrimitiveComponent.get({ ...id23, designator: 'C68' }), 'get old C68');
  out.removed.C68 = check(await eda.sch_SourcePrimitiveComponent.remove({ ...id23, primitiveId: old.value.primitiveId }), 'remove old C68');
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open();
  out.added.C68 = check(await eda.sch_SourcePrimitiveComponent.add({
    ...id23, libraryUuid: projectId, name: 'GRM1885C1H101JA01D', x: 530, y: 255,
    designator: 'C68', rotation: 90, mirror: false, properties: { Value: '100pF' }
  }), 're-add C68 with frame clearance');
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open();
  const positions = [['R32',300], ['C66',370], ['C67',450], ['C68',530]];
  const vgg = [240,320,260,320];
  out.readback = {};
  for (const [designator, expectedX] of positions) {
    const r = check(await eda.sch_SourcePrimitiveComponent.get({ ...id23, designator }), 'read ' + designator);
    const pin1 = r.value.pins.find(p => p.pinNumber === '1');
    const pin2 = r.value.pins.find(p => p.pinNumber === '2');
    if (!pin1 || !pin2 || pin2.x !== expectedX || pin2.y >= 320) throw new Error('Bad bias pins ' + designator);
    out.readback[designator] = { primitiveId: r.value.primitiveId, x: r.value.x, y: r.value.y, pins: r.value.pins };
    vgg.push(expectedX,320,expectedX,pin2.y,expectedX,320);
    if (designator === 'C68') {
      const groundY = pin1.y - 20;
      out.added.C68_GND_WIRE = check(await eda.sch_SourcePrimitiveWire.add({ ...id23, line: [pin1.x,pin1.y,pin1.x,groundY] }), 'add C68 ground wire');
      out.added.C68_GND = check(await eda.sch_SourcePrimitiveComponent.addNetFlag({ ...id23, type: 'Ground', net: 'GND', x: pin1.x, y: groundY, rotation: 0 }), 'add C68 ground');
    }
  }
  vgg.push(540,320);
  out.added.PA2_VGG_WIRE = check(await eda.sch_SourcePrimitiveWire.add({ ...id23, line: vgg }), 'restore PA2_VGG');
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open();
  const c68 = ((await eda.sch_PrimitiveComponent.getAll()) || []).find(c => c.designator === 'C68');
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const valueAttr = attrs.find(a => a.parentPrimitiveId === c68.primitiveId && a.key === 'Value');
  const designatorAttr = attrs.find(a => a.parentPrimitiveId === c68.primitiveId && a.key === 'Designator');
  const nameAttr = attrs.find(a => a.parentPrimitiveId === c68.primitiveId && a.key === 'Name');
  if (valueAttr) await eda.sch_PrimitiveAttribute.modify(valueAttr.primitiveId, { x: 555, y: 273, valueVisible: true, keyVisible: false });
  if (designatorAttr) await eda.sch_PrimitiveAttribute.modify(designatorAttr.primitiveId, { x: 555, y: 247, valueVisible: true, keyVisible: false });
  if (nameAttr) await eda.sch_PrimitiveAttribute.modify(nameAttr.primitiveId, { valueVisible: false, keyVisible: false });
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open();
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r16_layout_final', 'Protel2');
  out.netlist = await file.text();
  out.saved = await eda.sch_Document.save();
  out.persist = check(await eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs: 60000 }), 'persist');
} catch (e) {
  out.fatal = err(e);
  try { await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (_) {}
}
return out;
