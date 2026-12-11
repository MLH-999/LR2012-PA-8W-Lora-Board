const projectId = 'd68c5dab861e46ecb125114904b982b4';
const system = '0819f05c4eef4c71ace90d822a990e87';
const id23 = { projectId, schematicName: 'Schematic1', pageName: 'P23' };
const out = { added: {}, removed: {}, errors: [], attributes: {} };
const err = e => String(e && e.message || e);
const check = (r, label) => { if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error)); return r; };
const open = async uuid => {
  const tab = await eda.dmt_EditorControl.openDocument(uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || uuid, 30000);
  await new Promise(r => setTimeout(r, 800));
};
const parts = [
  ['C66', 'CL31B475KAHNNNE', '4.7uF/50V', 360],
  ['C67', 'GRM1885C1H102JA01D', '1nF', 410],
  ['C68', 'GRM1885C1H101JA01D', '100pF', 460]
];
try {
  await open('8dffb45725eac925');
  for (const [designator] of parts) {
    const old = check(await eda.sch_SourcePrimitiveComponent.get({ ...id23, designator }), 'get old ' + designator);
    if (!old.value || old.value.y !== 200) throw new Error('Unexpected position for ' + designator);
    out.removed[designator] = check(await eda.sch_SourcePrimitiveComponent.remove({ ...id23, primitiveId: old.value.primitiveId }), 'remove ' + designator);
  }
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open('8dffb45725eac925');
  for (const [designator, name, value, x] of parts) {
    out.added[designator] = check(await eda.sch_SourcePrimitiveComponent.add({
      ...id23, libraryUuid: system, name, x, y: 300, designator, rotation: 90, mirror: false,
      properties: { Value: value }
    }), 're-add ' + designator);
  }
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open('8dffb45725eac925');
  out.readback = {};
  for (const [designator] of parts) {
    const r = check(await eda.sch_SourcePrimitiveComponent.get({ ...id23, designator }), 'read ' + designator);
    out.readback[designator] = r.value;
  }
  const wanted = new Set(parts.map(p => p[0]));
  const comps = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => wanted.has(c.designator));
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  for (const c of comps) {
    const valueAttr = attrs.find(a => a.parentPrimitiveId === c.primitiveId && a.key === 'Value');
    const nameAttr = attrs.find(a => a.parentPrimitiveId === c.primitiveId && a.key === 'Name');
    if (valueAttr) await eda.sch_PrimitiveAttribute.modify(valueAttr.primitiveId, { valueVisible: true, keyVisible: false });
    if (nameAttr) await eda.sch_PrimitiveAttribute.modify(nameAttr.primitiveId, { valueVisible: false, keyVisible: false });
    out.attributes[c.designator] = { valueVisible: !!valueAttr, nameHidden: !!nameAttr };
  }
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open('8dffb45725eac925');
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r4b_reposition_bias_caps', 'Protel2');
  out.netlist = await file.text();
  out.saved = await eda.sch_Document.save();
} catch (e) {
  out.fatal = err(e);
  try { await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (_) {}
}
return out;
