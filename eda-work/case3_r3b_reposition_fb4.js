const projectId = 'd68c5dab861e46ecb125114904b982b4';
const system = '0819f05c4eef4c71ace90d822a990e87';
const id23 = { projectId, schematicName: 'Schematic1', pageName: 'P23' };
const out = { added: {}, removed: {}, errors: [] };
const err = e => String(e && e.message || e);
const check = (r, label) => { if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error)); return r; };
const open = async uuid => {
  const tab = await eda.dmt_EditorControl.openDocument(uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || uuid, 30000);
  await new Promise(r => setTimeout(r, 800));
};
try {
  await open('8dffb45725eac925');
  const old = check(await eda.sch_SourcePrimitiveComponent.get({ ...id23, designator: 'FB4' }), 'get old FB4');
  if (!old.value || old.value.x !== 300 || old.value.y !== 180) throw new Error('Unexpected FB4 state; refusing correction');
  out.removed.FB4 = check(await eda.sch_SourcePrimitiveComponent.remove({ ...id23, primitiveId: old.value.primitiveId }), 'remove misplaced FB4');
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open('8dffb45725eac925');
  if (((await eda.sch_PrimitiveComponent.getAll()) || []).some(c => c.designator === 'FB4')) throw new Error('FB4 still present after remove');
  out.added.FB4 = check(await eda.sch_SourcePrimitiveComponent.add({
    ...id23, libraryUuid: system, name: 'BLM31KN121SH1L',
    x: 300, y: 650, designator: 'FB4', rotation: 0, mirror: false,
    properties: { Value: '120R@100MHz/6A' }
  }), 're-add FB4 at corrected position');
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open('8dffb45725eac925');
  const source = check(await eda.sch_SourcePrimitiveComponent.get({ ...id23, designator: 'FB4' }), 'read corrected FB4');
  out.readback = source.value;
  out.canvas = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => c.designator === 'FB4');
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r3b_reposition_fb4', 'Protel2');
  out.netlist = await file.text();
  out.saved = await eda.sch_Document.save();
} catch (e) {
  out.fatal = err(e);
  try { await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (_) {}
}
return out;
