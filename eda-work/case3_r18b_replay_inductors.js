const projectId = 'd68c5dab861e46ecb125114904b982b4';
const system = '0819f05c4eef4c71ace90d822a990e87';
const pageUuid = '8dffb45725eac925';
const id23 = { projectId, schematicName: 'Schematic1', pageName: 'P23' };
const out = { designatorAudit: {}, removed: {}, added: {}, readback: {}, attributes: {}, removedText: {}, addedText: {}, errors: [] };
const err = e => String(e && (e.stack || e.message) || e);
const check = (r, label) => { if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error)); return r; };
const open = async uuid => {
  const tab = await eda.dmt_EditorControl.openDocument(uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || uuid, 30000);
  await new Promise(r => setTimeout(r, 1200));
};
const parts = [
  { designator: 'L31', name: 'LQW18AN18NG80D', value: '18nH', x: 850, y: 300, pins: { '1': [830,300], '2': [870,300] }, designatorPos: [835,305], valuePos: [825,280] },
  { designator: 'L32', name: 'XR1111SQ-47NJLC', value: '47nH', x: 600, y: 650, pins: { '1': [580,650], '2': [620,650] }, designatorPos: [585,655], valuePos: [580,635] }
];
try {
  for (const [page, uuid] of [['P21','87d3349289e30d13'], ['P22','8176075c0e165cd6'], ['P23',pageUuid]]) {
    await open(uuid);
    const all = (await eda.sch_PrimitiveComponent.getAll()) || [];
    out.designatorAudit[page] = all.filter(c => ['L31','L32'].includes(c.designator)).map(c => c.designator);
  }
  if (out.designatorAudit.P21.length || out.designatorAudit.P22.length || out.designatorAudit.P23.sort().join(',') !== 'L31,L32') throw new Error('Unexpected L31/L32 designator occupancy');
  await open(pageUuid);
  for (const p of parts) {
    const old = check(await eda.sch_SourcePrimitiveComponent.get({ ...id23, designator: p.designator }), 'get replaced ' + p.designator);
    out.removed[p.designator] = check(await eda.sch_SourcePrimitiveComponent.remove({ ...id23, primitiveId: old.value.primitiveId }), 'remove replaced ' + p.designator);
  }
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open(pageUuid);
  const remaining = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => ['L31','L32'].includes(c.designator));
  if (remaining.length) throw new Error('Old inductors still present after remove');
  for (const p of parts) {
    out.added[p.designator] = check(await eda.sch_SourcePrimitiveComponent.add({
      ...id23, libraryUuid: system, name: p.name, x: p.x, y: p.y,
      designator: p.designator, rotation: 0, mirror: false, properties: { Value: p.value }
    }), 're-add ' + p.designator);
  }
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open(pageUuid);
  for (const p of parts) {
    const r = check(await eda.sch_SourcePrimitiveComponent.get({ ...id23, designator: p.designator }), 'read re-added ' + p.designator);
    const v = r.value;
    if (v.x !== p.x || v.y !== p.y) throw new Error(p.designator + ' re-add origin mismatch: ' + v.x + ',' + v.y);
    for (const pin of v.pins) {
      const expected = p.pins[pin.pinNumber];
      if (!expected || pin.x !== expected[0] || pin.y !== expected[1]) throw new Error(p.designator + ' re-add pin mismatch: ' + JSON.stringify(v.pins));
    }
    out.readback[p.designator] = v;
  }
  const comps = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => ['L31','L32'].includes(c.designator));
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  for (const p of parts) {
    const c = comps.find(c => c.designator === p.designator);
    if (!c || c.component.name !== p.name || !c.footprint || !c.footprint.uuid) throw new Error('Binding check failed: ' + p.designator);
    const valueAttr = attrs.find(a => a.parentPrimitiveId === c.primitiveId && a.key === 'Value');
    const designatorAttr = attrs.find(a => a.parentPrimitiveId === c.primitiveId && a.key === 'Designator');
    const nameAttr = attrs.find(a => a.parentPrimitiveId === c.primitiveId && a.key === 'Name');
    if (valueAttr) await eda.sch_PrimitiveAttribute.modify(valueAttr.primitiveId, { value: p.value, x: p.valuePos[0], y: p.valuePos[1], valueVisible: true, keyVisible: false });
    if (designatorAttr) await eda.sch_PrimitiveAttribute.modify(designatorAttr.primitiveId, { value: p.designator, x: p.designatorPos[0], y: p.designatorPos[1], valueVisible: true, keyVisible: false });
    if (nameAttr) await eda.sch_PrimitiveAttribute.modify(nameAttr.primitiveId, { valueVisible: false, keyVisible: false });
    out.attributes[p.designator] = { value: p.value, model: c.component.name, footprint: c.footprint.name, supplierPart: c.supplierId, nameHidden: !!nameAttr };
  }
  const texts = (await eda.sch_PrimitiveText.getAll()) || [];
  const oldNote = texts.find(t => {
    const content = typeof t.getState_Content === 'function' ? t.getState_Content() : (t.content || t.text);
    return content && content.includes('L32：0.8mm漆包线');
  });
  if (!oldNote) throw new Error('Old winding note not found');
  const oldNoteId = typeof oldNote.getState_PrimitiveId === 'function' ? oldNote.getState_PrimitiveId() : oldNote.primitiveId;
  out.removedText.windingNote = check(await eda.sch_SourcePrimitiveText.remove({ ...id23, primitiveId: oldNoteId }), 'remove winding note');
  out.addedText.standardInductorNote = check(await eda.sch_SourcePrimitiveText.add({
    ...id23, x: 680, y: 585, rotation: 0,
    text: 'L31：18nH / 1.4A；L32：47nH / 4.4A\n标准贴片电感；打样重新调匹配并测温'
  }), 'add standard inductor note');
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open(pageUuid);
  out.canvasAfter = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => ['L31','L32'].includes(c.designator));
  out.wires = ((await eda.sch_PrimitiveWire.getAll()) || []).filter(w => {
    const line = w.line || [];
    for (let i = 0; i < line.length; i += 2) if ((line[i] === 830 || line[i] === 870) && line[i+1] === 300 || (line[i] === 580 || line[i] === 620) && line[i+1] === 650) return true;
    return false;
  }).map(w => ({ primitiveId: w.primitiveId, line: w.line, net: w.net }));
  out.notes = ((await eda.sch_PrimitiveText.getAll()) || []).map(t => typeof t.getState_Content === 'function' ? t.getState_Content() : (t.content || t.text)).filter(Boolean);
  if (out.notes.some(t => t.includes('漆包线') || t.includes('内径') || t.includes('匝'))) throw new Error('Winding note still present');
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r18b_standard_inductors', 'Protel2');
  out.netlist = await file.text();
  out.saved = await eda.sch_Document.save();
  out.persist = check(await eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs: 60000 }), 'persist');
} catch (e) {
  out.fatal = err(e);
  try { await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (_) {}
}
return out;
