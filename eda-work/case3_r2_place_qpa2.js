const projectId = 'd68c5dab861e46ecb125114904b982b4';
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
  const project = await eda.dmt_Project.getCurrentProjectInfo();
  if (!project || project.uuid !== projectId) throw new Error('Unexpected project');
  for (const [page, uuid] of [['P21', '87d3349289e30d13'], ['P22', '8176075c0e165cd6'], ['P23', '8dffb45725eac925']]) {
    await open(uuid);
    const all = (await eda.sch_PrimitiveComponent.getAll()) || [];
    out.designatorAudit[page] = all.filter(c => c.designator).map(c => c.designator).sort();
    if (all.some(c => c.designator === 'Q_PA2')) throw new Error('Q_PA2 already exists on ' + page);
  }
  await open('8dffb45725eac925');
  out.added.Q_PA2 = check(await eda.sch_SourcePrimitiveComponent.add({
    ...id23,
    libraryUuid: projectId,
    name: 'HTL7G06S009P',
    x: 600,
    y: 400,
    designator: 'Q_PA2',
    rotation: 0,
    mirror: false,
    properties: { Value: 'HTL7G06S009P' }
  }), 'add Q_PA2');
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open('8dffb45725eac925');
  const source = check(await eda.sch_SourcePrimitiveComponent.get({ ...id23, designator: 'Q_PA2' }), 'read Q_PA2');
  out.readback = source.value;
  out.canvas = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => c.designator === 'Q_PA2');
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r2_place_qpa2', 'Protel2');
  out.netlist = await file.text();
  out.saved = await eda.sch_Document.save();
} catch (e) {
  out.fatal = err(e);
  try { await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (_) {}
}
return out;
