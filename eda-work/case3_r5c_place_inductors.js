const projectId = 'd68c5dab861e46ecb125114904b982b4';
const system = '0819f05c4eef4c71ace90d822a990e87';
const id23 = { projectId, schematicName: 'Schematic1', pageName: 'P23' };
const out = { added: {}, errors: [], attributes: {}, designatorAudit: {} };
const err = e => { try { return JSON.stringify(e); } catch (_) { return String(e && e.message || e); } };
const check = (r, label) => { if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error)); return r; };
const open = async uuid => {
  const tab = await eda.dmt_EditorControl.openDocument(uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || uuid, 30000);
  await new Promise(r => setTimeout(r, 800));
};
const parts = [
  ['L30', system, 'LQW18AN5N6D00D', '5.6nH', 460, 370, 90],
  ['L31', projectId, 'AIR_COIL_4T_ID1.2_D0.4', '4T/ID1.2/D0.4', 850, 300, 0],
  ['L32', projectId, 'AIR_COIL_8T_ID1.5_D0.8', '8T/ID1.5/D0.8', 600, 650, 0]
];
try {
  const wanted = new Set(parts.map(p => p[0]));
  for (const [page, uuid] of [['P21', '87d3349289e30d13'], ['P22', '8176075c0e165cd6'], ['P23', '8dffb45725eac925']]) {
    await open(uuid);
    const all = (await eda.sch_PrimitiveComponent.getAll()) || [];
    out.designatorAudit[page] = all.filter(c => c.designator).map(c => c.designator).sort();
    const clash = all.filter(c => wanted.has(c.designator)).map(c => c.designator);
    if (clash.length) throw new Error('Designators already exist on ' + page + ': ' + clash.join(','));
  }
  await open('8dffb45725eac925');
  for (const [designator, libraryUuid, name, value, x, y, rotation] of parts) {
    out.added[designator] = check(await eda.sch_SourcePrimitiveComponent.add({
      ...id23, libraryUuid, name, x, y, designator, rotation, mirror: false,
      properties: { Value: value }
    }), 'add ' + designator);
  }
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open('8dffb45725eac925');
  out.readback = {};
  for (const [designator] of parts) {
    const r = check(await eda.sch_SourcePrimitiveComponent.get({ ...id23, designator }), 'read ' + designator);
    out.readback[designator] = r.value;
  }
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
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r5c_place_inductors', 'Protel2');
  out.netlist = await file.text();
  out.saved = await eda.sch_Document.save();
} catch (e) {
  out.fatal = err(e);
  try { await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (_) {}
}
return out;
