const projectUuid = 'd68c5dab861e46ecb125114904b982b4';
const out = { before: [], modified: [], after: [], errors: [] };
const wanted = ['C52', 'C53', 'C54', 'C55'];
const project = await eda.dmt_Project.getCurrentProjectInfo();
if (!project || project.uuid !== projectUuid) throw new Error('Unexpected project: ' + JSON.stringify(project));
const tab = await eda.dmt_EditorControl.openDocument('87d3349289e30d13');
await eda.dmt_EditorControl.waitForDocumentReady(tab || '87d3349289e30d13', 30000);
await new Promise(r => setTimeout(r, 800));
const components = (await eda.sch_PrimitiveComponent.getAll()) || [];
const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
for (const designator of wanted) {
  const c = components.find(x => x.designator === designator && x.componentType === 'part');
  if (!c) { out.errors.push(designator + ': component missing'); continue; }
  const a = attrs.find(x => x.parentPrimitiveId === c.primitiveId && x.key === 'Value');
  if (!a) { out.errors.push(designator + ': Value attribute missing'); continue; }
  out.before.push({ designator, componentId: c.primitiveId, attribute: a });
  if (a.valueVisible !== true || a.keyVisible !== false) {
    try {
      const result = await eda.sch_PrimitiveAttribute.modify(a.primitiveId, { valueVisible: true, keyVisible: false });
      out.modified.push({ designator, attributeId: a.primitiveId, result });
    } catch (e) {
      out.errors.push(designator + ': ' + String(e && e.message || e));
    }
  }
}
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
await eda.dmt_EditorControl.openDocument('87d3349289e30d13');
await eda.dmt_EditorControl.waitForDocumentReady('87d3349289e30d13', 30000);
const componentsAfter = (await eda.sch_PrimitiveComponent.getAll()) || [];
const attrsAfter = (await eda.sch_PrimitiveAttribute.getAll()) || [];
for (const designator of wanted) {
  const c = componentsAfter.find(x => x.designator === designator && x.componentType === 'part');
  const a = c && attrsAfter.find(x => x.parentPrimitiveId === c.primitiveId && x.key === 'Value');
  out.after.push({ designator, value: a && a.value, valueVisible: a && a.valueVisible, keyVisible: a && a.keyVisible, attributeId: a && a.primitiveId });
  if (!a || a.valueVisible !== true || a.keyVisible !== false) out.errors.push(designator + ': Value visibility readback failed');
}
out.erc = await eda.sch_Drc.check(false, false, true);
const file = await eda.sch_ManufactureData.getNetlistFile('LR2012_k9_final_power', 'Protel2');
out.netlist = await file.text();
return out;
