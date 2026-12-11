const projectUuid = 'd68c5dab861e46ecb125114904b982b4';
const out = { closed: {}, pages: {}, values: [], errors: [] };
for (const [name, tabId] of Object.entries({
  P21: '87d3349289e30d13@d68c5dab861e46ecb125114904b982b4',
  P22: '8176075c0e165cd6@d68c5dab861e46ecb125114904b982b4'
})) {
  try { out.closed[name] = await eda.dmt_EditorControl.closeDocument(tabId); }
  catch (e) { out.closed[name] = String(e && e.message || e); }
}
await new Promise(r => setTimeout(r, 2000));
out.openedProject = await eda.dmt_Project.openProject(projectUuid);
out.projectReady = await eda.dmt_Project.waitForReady(projectUuid, 60000);
for (const [name, uuid] of [['P21', '87d3349289e30d13'], ['P22', '8176075c0e165cd6']]) {
  const tabId = await eda.dmt_EditorControl.openDocument(uuid);
  const ready = await eda.dmt_EditorControl.waitForDocumentReady(tabId || uuid, 30000);
  await new Promise(r => setTimeout(r, 1000));
  const components = (await eda.sch_PrimitiveComponent.getAll()) || [];
  out.pages[name] = { tabId, ready, partCount: components.filter(c => c.componentType === 'part').length };
  if (name === 'P21') {
    const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
    for (const designator of ['C52', 'C53', 'C54', 'C55']) {
      const c = components.find(x => x.componentType === 'part' && x.designator === designator);
      const a = c && attrs.find(x => x.parentPrimitiveId === c.primitiveId && x.key === 'Value');
      out.values.push({ designator, value: a && a.value, valueVisible: a && a.valueVisible, keyVisible: a && a.keyVisible });
      if (!a || a.valueVisible !== true || a.keyVisible !== false) out.errors.push(designator + ': saved Value visibility mismatch');
    }
  }
}
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
out.erc = await eda.sch_Drc.check(false, false, true);
const file = await eda.sch_ManufactureData.getNetlistFile('LR2012_k9_online_reopened', 'Protel2');
out.netlist = await file.text();
return out;
