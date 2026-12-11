const projectUuid = 'd68c5dab861e46ecb125114904b982b4';
const project = await eda.dmt_Project.getCurrentProjectInfo();
if (!project || project.uuid !== projectUuid) throw new Error('Unexpected project: ' + JSON.stringify(project));
const out = {
  mode: 'READ_ONLY_NO_SAVE_NO_SOURCE_WRITE',
  project: { uuid: project.uuid, name: project.name },
  schematics: await eda.dmt_Schematic.getAllSchematicsInfo(),
  pages: {},
  source: {}
};
for (const [name, uuid] of [['P21', '87d3349289e30d13'], ['P22', '8176075c0e165cd6']]) {
  const tabId = await eda.dmt_EditorControl.openDocument(uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tabId, 30000);
  await new Promise(r => setTimeout(r, 1200));
  const components = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const parts = components.filter(c => c.componentType === 'part');
  out.pages[name] = {
    uuid,
    tabId,
    partCount: parts.length,
    parts: parts.map(c => ({
      primitiveId: c.primitiveId,
      designator: c.designator,
      name: c.name,
      x: c.x,
      y: c.y,
      rotation: c.rotation,
      properties: c.properties || null
    }))
  };
}
for (const [pageName, designators] of Object.entries({
  P21: ['U3', 'U4', 'C43', 'C48'],
  P22: ['Q1', 'Q2', 'Q3', 'R20', 'R21', 'R22', 'R23', 'C40', 'C43', 'C48', 'C49', 'C50', 'C51']
})) {
  for (const designator of designators) {
    const result = await eda.sch_SourcePrimitiveComponent.get({
      projectId: projectUuid,
      schematicName: 'Schematic1',
      pageName,
      designator
    });
    out.source[pageName + '.' + designator] = result && result.value ? result.value : result;
  }
}
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
const file = await eda.sch_ManufactureData.getNetlistFile('case3_stage2_review_current', 'Protel2');
out.netlist = await file.text();
return out;
