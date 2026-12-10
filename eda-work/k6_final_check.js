const out = {};
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
out.saveBefore = await eda.sch_Document.save();
out.pages = {};
const allDesignators = [];
for (const [page, uuid] of [['P21', '87d3349289e30d13'], ['P22', '8176075c0e165cd6']]) {
  try { await eda.dmt_EditorControl.openDocument(uuid); } catch (e) {}
  try { await eda.dmt_EditorControl.waitForDocumentReady(uuid, 30000); } catch (e) {}
  await new Promise(r => setTimeout(r, 1000));
  const cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const parts = cs.filter(c => c.componentType === 'part').map(c => ({
    primitiveId: c.primitiveId,
    designator: c.designator,
    name: c.name,
    x: c.x,
    y: c.y,
    rotation: c.rotation,
    component: c.component,
    otherProperty: c.otherProperty
  })).sort((a, b) => String(a.designator).localeCompare(String(b.designator), undefined, { numeric: true }));
  out.pages[page] = parts;
  for (const c of parts) allDesignators.push({ page, designator: c.designator, primitiveId: c.primitiveId });
}
const counts = {};
for (const c of allDesignators) {
  const key = String(c.designator || '');
  (counts[key] ||= []).push(c);
}
out.duplicateDesignators = Object.fromEntries(Object.entries(counts).filter(([, v]) => v.length > 1));
const q = await eda.sch_SourcePrimitiveComponent.get({ projectId: 'd68c5dab861e46ecb125114904b982b4', schematicName: 'Schematic1', pageName: 'P22', designator: 'Q1' });
out.q1 = q && q.ok ? {
  primitiveId: q.value.primitiveId,
  designator: q.value.designator,
  x: q.value.x,
  y: q.value.y,
  rotation: q.value.rotation,
  properties: q.value.properties,
  pins: q.value.pins
} : q;
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
out.erc = await eda.sch_Drc.check(false, false, true);
out.errorCount = out.erc.filter(x => x.type === 'error').length;
out.fatalErrors = out.erc.filter(x => x.type === 'fatalError');
out.saveAfter = await eda.sch_Document.save();
return out;
