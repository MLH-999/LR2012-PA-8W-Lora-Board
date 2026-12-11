const projectId = 'd68c5dab861e46ecb125114904b982b4';
const pageUuid = '87d3349289e30d13';
const id21 = { projectId, schematicName: 'Schematic1', pageName: 'P21' };
const targetId = 'c3411bd755de9e7a';
const out = { errors: [] };
const err = e => { try { return JSON.stringify(e); } catch (_) { return String(e && e.message || e); } };
const check = (r, label) => {
  if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error));
  return r;
};
try {
  const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || pageUuid, 30000);
  await new Promise(r => setTimeout(r, 800));
  const before = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const target = before.find(c => c.primitiveId === targetId);
  if (!target || target.componentType !== 'netflag' || target.net !== 'PA_OUT') {
    throw new Error('Expected P21 PA_OUT flag not found: ' + JSON.stringify(target || null));
  }
  if (target.x !== 860 || target.y !== 700) {
    throw new Error('P21 PA_OUT flag moved; refusing ambiguous edit: ' + JSON.stringify(target));
  }
  out.before = { primitiveId: target.primitiveId, net: target.net, x: target.x, y: target.y, rotation: target.rotation };
  out.removed = check(await eda.sch_SourcePrimitiveComponent.removeNetFlag({ ...id21, primitiveId: targetId }), 'remove P21 PA_OUT flag');
  out.added = check(await eda.sch_SourcePrimitiveComponent.addNetFlag({ ...id21, type: 'Power', net: 'PA2_OUT', x: 860, y: 700, rotation: target.rotation || 0 }), 'add P21 PA2_OUT flag');
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await new Promise(r => setTimeout(r, 1200));
  await eda.dmt_EditorControl.openDocument(pageUuid);
  out.readbackFlags = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => c.componentType === 'netflag' && (c.net === 'PA_OUT' || c.net === 'PA2_OUT')).map(c => ({ primitiveId: c.primitiveId, net: c.net, x: c.x, y: c.y, rotation: c.rotation }));
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r12_final_link', 'Protel2');
  out.netlist = await file.text();
  out.saved = await eda.sch_Document.save();
  out.persist = check(await eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs: 60000 }), 'persist');
} catch (e) {
  out.fatal = err(e);
  try { await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (_) {}
}
return out;
