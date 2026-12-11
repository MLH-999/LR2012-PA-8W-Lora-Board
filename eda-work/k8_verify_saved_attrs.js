const out = {};
for (const [page, uuid] of [['P21', '87d3349289e30d13'], ['P22', '8176075c0e165cd6']]) {
  await eda.dmt_EditorControl.openDocument(uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(uuid, 30000);
  const comps = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => c.componentType === 'part' && /^C\d+$/.test(c.designator || ''));
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  out[page] = comps.map(c => {
    const value = attrs.find(a => a.parentPrimitiveId === c.primitiveId && a.key === 'Value');
    const name = attrs.find(a => a.parentPrimitiveId === c.primitiveId && a.key === 'Name');
    return { designator: c.designator, value: value && value.value, valueVisible: value && value.valueVisible, nameVisible: name && name.valueVisible };
  });
}
return out;
