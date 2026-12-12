const expected = '5da3c7180c2b4eb09df36a0045f82e65';
const project = await eda.dmt_Project.getCurrentProjectInfo();
if (!project || project.uuid !== expected) throw new Error('Unexpected project');
const pages = [
  ['充电板V1.0', '0f3800107aff71e0'],
  ['充电板V1.1', '3bf0ac22d5774511'],
  ['Type-C充电板', 'f37e58769102dfcd'],
];
const out = {mode: 'READ_ONLY', pages: {}};
for (const [name, uuid] of pages) {
  const tabId = await eda.dmt_EditorControl.openDocument(uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tabId, 30000);
  await new Promise(r => setTimeout(r, 1000));
  const components = (await eda.sch_PrimitiveComponent.getAll()) || [];
  out.pages[name] = components.filter(c => c.componentType === 'part').map(c => ({
    primitiveId: c.primitiveId,
    designator: c.designator,
    name: c.name,
    x: c.x,
    y: c.y,
    rotation: c.rotation,
    properties: c.properties || null,
  }));
}
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs: 60000});
const file = await eda.sch_ManufactureData.getNetlistFile('case5_existing_battery', 'Protel2');
out.netlist = await file.text();
return out;
