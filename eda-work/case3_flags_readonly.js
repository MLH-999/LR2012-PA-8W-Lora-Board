const out = {};
for (const [page, uuid] of [['P21', '87d3349289e30d13'], ['P22', '8176075c0e165cd6']]) {
  const tab = await eda.dmt_EditorControl.openDocument(uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || uuid, 30000);
  await new Promise(r => setTimeout(r, 700));
  const all = (await eda.sch_PrimitiveComponent.getAll()) || [];
  out[page] = all.filter(c => !c.designator || c.componentType !== 'part').map(c => ({
    primitiveId: c.primitiveId, primitiveType: c.primitiveType, componentType: c.componentType,
    x: c.x, y: c.y, rotation: c.rotation, net: c.net, name: c.name,
    designator: c.designator, otherProperty: c.otherProperty
  }));
}
return out;
