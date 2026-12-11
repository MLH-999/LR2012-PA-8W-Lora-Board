const projectId = 'd68c5dab861e46ecb125114904b982b4';
const pageUuid = '8dffb45725eac925';
const id23 = { projectId, schematicName: 'Schematic1', pageName: 'P23' };
const out = { removed: {}, added: {}, readback: {}, attributes: {}, errors: [] };
const err = e => { try { return JSON.stringify(e); } catch (_) { return String(e && e.message || e); } };
const check = (r, label) => { if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error)); return r; };
const open = async () => {
  const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || pageUuid, 30000);
  await new Promise(r => setTimeout(r, 900));
};
const parts = [
  { designator: 'R32', name: '0402WGF2871TCE', value: '2.87k', x: 300, y: 235, rotation: 90, oldGround: [300,250], oldWire: '7157a3154c7b003d' },
  { designator: 'C66', name: 'CL31B475KAHNNNE', value: '4.7uF/25V', x: 370, y: 235, rotation: 90, oldGround: [360,265], oldWire: '0be7501c556d8110' },
  { designator: 'C67', name: 'GRM1885C1H102JA01D', value: '1nF', x: 450, y: 235, rotation: 90, oldGround: [410,260], oldWire: '6163c246bc380ee9' },
  { designator: 'C68', name: 'GRM1885C1H101JA01D', value: '100pF', x: 530, y: 235, rotation: 90, oldGround: [460,265], oldWire: 'cc6e1e269ac05a20' }
];
try {
  await open();
  const oldFlags = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => c.componentType === 'netflag' && c.net === 'GND');
  for (const p of parts) {
    const flag = oldFlags.find(f => f.x === p.oldGround[0] && f.y === p.oldGround[1]);
    if (!flag) throw new Error('Old bias GND flag missing: ' + p.designator);
    out.removed[p.designator + '_GND_WIRE'] = check(await eda.sch_SourcePrimitiveWire.remove({ ...id23, primitiveId: p.oldWire }), 'remove old bias GND wire ' + p.designator);
    out.removed[p.designator + '_GND'] = check(await eda.sch_SourcePrimitiveComponent.removeNetFlag({ ...id23, primitiveId: flag.primitiveId }), 'remove old bias GND ' + p.designator);
  }
  out.removed.PA2_VGG_WIRE = check(await eda.sch_SourcePrimitiveWire.remove({ ...id23, primitiveId: '42faa03fd8864a25' }), 'remove old PA2_VGG wire');
  for (const p of parts) {
    const old = check(await eda.sch_SourcePrimitiveComponent.get({ ...id23, designator: p.designator }), 'get old ' + p.designator);
    out.removed[p.designator] = check(await eda.sch_SourcePrimitiveComponent.remove({ ...id23, primitiveId: old.value.primitiveId }), 'remove old ' + p.designator);
  }
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open();
  for (const p of parts) {
    out.added[p.designator] = check(await eda.sch_SourcePrimitiveComponent.add({
      ...id23, libraryUuid: projectId, name: p.name, x: p.x, y: p.y,
      designator: p.designator, rotation: p.rotation, mirror: false,
      properties: { Value: p.value }
    }), 're-add ' + p.designator);
  }
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open();
  for (const p of parts) {
    const r = check(await eda.sch_SourcePrimitiveComponent.get({ ...id23, designator: p.designator }), 'read moved ' + p.designator);
    const pin1 = r.value.pins.find(pin => pin.pinNumber === '1');
    const pin2 = r.value.pins.find(pin => pin.pinNumber === '2');
    if (!pin1 || !pin2 || pin2.y >= 320 || pin1.x !== p.x || pin2.x !== p.x) throw new Error('Unexpected moved pins for ' + p.designator);
    out.readback[p.designator] = { primitiveId: r.value.primitiveId, x: r.value.x, y: r.value.y, properties: r.value.properties, pins: r.value.pins };
    p.pin1 = pin1;
    p.pin2 = pin2;
  }

  // One folded Source wire group keeps every bias branch in the same physical net.
  const vgg = [240,320,260,320];
  for (const p of parts) vgg.push(p.x,320,p.x,p.pin2.y,p.x,320);
  vgg.push(540,320);
  out.added.PA2_VGG_WIRE = check(await eda.sch_SourcePrimitiveWire.add({ ...id23, line: vgg }), 'add reorganized PA2_VGG');
  for (const p of parts) {
    const groundY = p.pin1.y - 20;
    const line = [p.pin1.x, p.pin1.y, p.pin1.x, groundY];
    out.added[p.designator + '_GND_WIRE'] = check(await eda.sch_SourcePrimitiveWire.add({ ...id23, line }), 'add bias GND wire ' + p.designator);
    out.added[p.designator + '_GND'] = check(await eda.sch_SourcePrimitiveComponent.addNetFlag({ ...id23, type: 'Ground', net: 'GND', x: p.pin1.x, y: groundY, rotation: 0 }), 'add bias GND ' + p.designator);
  }

  // Move the switch-risk note below the rearranged bias network.
  const texts = (await eda.sch_PrimitiveText.getAll()) || [];
  const risk = texts.find(t => {
    const content = typeof t.getState_Content === 'function' ? t.getState_Content() : (t.content || t.text);
    return content && content.includes('SKY13330风险');
  });
  if (risk) {
    const primitiveId = typeof risk.getState_PrimitiveId === 'function' ? risk.getState_PrimitiveId() : risk.primitiveId;
    const content = typeof risk.getState_Content === 'function' ? risk.getState_Content() : (risk.content || risk.text);
    out.removed.SKY_NOTE = check(await eda.sch_SourcePrimitiveText.remove({ ...id23, primitiveId }), 'remove old switch note');
    out.added.SKY_NOTE = check(await eda.sch_SourcePrimitiveText.add({ ...id23, text: content, x: 80, y: 165, rotation: 0 }), 'move switch note');
  }

  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open();
  const wanted = new Set(parts.map(p => p.designator));
  const comps = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => wanted.has(c.designator));
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  for (const c of comps) {
    const valueAttr = attrs.find(a => a.parentPrimitiveId === c.primitiveId && a.key === 'Value');
    const designatorAttr = attrs.find(a => a.parentPrimitiveId === c.primitiveId && a.key === 'Designator');
    const nameAttr = attrs.find(a => a.parentPrimitiveId === c.primitiveId && a.key === 'Name');
    if (valueAttr) await eda.sch_PrimitiveAttribute.modify(valueAttr.primitiveId, { x: c.x + 25, y: c.y + 18, valueVisible: true, keyVisible: false });
    if (designatorAttr) await eda.sch_PrimitiveAttribute.modify(designatorAttr.primitiveId, { x: c.x + 25, y: c.y - 8, valueVisible: true, keyVisible: false });
    if (nameAttr) await eda.sch_PrimitiveAttribute.modify(nameAttr.primitiveId, { valueVisible: false, keyVisible: false });
    out.attributes[c.designator] = { valuePositioned: !!valueAttr, designatorPositioned: !!designatorAttr, nameHidden: !!nameAttr };
  }
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open();
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r15_bias_layout', 'Protel2');
  out.netlist = await file.text();
  out.saved = await eda.sch_Document.save();
  out.persist = check(await eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs: 60000 }), 'persist');
} catch (e) {
  out.fatal = err(e);
  try { await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (_) {}
}
return out;
