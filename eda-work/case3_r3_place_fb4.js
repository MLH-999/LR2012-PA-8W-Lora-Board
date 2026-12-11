const projectId = 'd68c5dab861e46ecb125114904b982b4';
const system = '0819f05c4eef4c71ace90d822a990e87';
const id23 = { projectId, schematicName: 'Schematic1', pageName: 'P23' };
const out = { added: {}, errors: [], designatorAudit: {} };
const err = e => String(e && e.message || e);
const check = (r, label) => { if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error)); return r; };
const open = async uuid => {
  const tab = await eda.dmt_EditorControl.openDocument(uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || uuid, 30000);
  await new Promise(r => setTimeout(r, 800));
};
try {
  for (const [page, uuid] of [['P21', '87d3349289e30d13'], ['P22', '8176075c0e165cd6'], ['P23', '8dffb45725eac925']]) {
    await open(uuid);
    const all = (await eda.sch_PrimitiveComponent.getAll()) || [];
    out.designatorAudit[page] = all.filter(c => c.designator).map(c => c.designator).sort();
    if (all.some(c => c.designator === 'FB4')) throw new Error('FB4 already exists on ' + page);
  }
  await open('8dffb45725eac925');
  out.added.FB4 = check(await eda.sch_SourcePrimitiveComponent.add({
    ...id23, libraryUuid: system, name: 'BLM31KN121SH1L',
    x: 300, y: 180, designator: 'FB4', rotation: 0, mirror: false,
    properties: { Value: '120R@100MHz/6A' }
  }), 'add FB4');
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open('8dffb45725eac925');
  const source = check(await eda.sch_SourcePrimitiveComponent.get({ ...id23, designator: 'FB4' }), 'read FB4');
  out.readback = source.value;
  out.canvas = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => c.designator === 'FB4');
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r3_place_fb4', 'Protel2');
  out.netlist = await file.text();
  out.saved = await eda.sch_Document.save();
} catch (e) {
  out.fatal = err(e);
  try { await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (_) {}
}
return out;
