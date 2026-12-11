const projectId = 'd68c5dab861e46ecb125114904b982b4';
const pages = [
  ['P21', '87d3349289e30d13'],
  ['P22', '8176075c0e165cd6'],
  ['P23', '8dffb45725eac925']
];
const out = { saved: {}, closed: {}, pages: {}, errors: [] };
const err = e => { try { return JSON.stringify(e); } catch (_) { return String(e && e.message || e); } };
const check = (r, label) => {
  if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error));
  return r;
};
const open = async uuid => {
  const tab = await eda.dmt_EditorControl.openDocument(uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || uuid, 30000);
  await new Promise(r => setTimeout(r, 1000));
  return tab || uuid;
};
try {
  for (const [name, uuid] of pages) {
    await open(uuid);
    await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
    out.saved[name] = await eda.sch_Document.save();
  }
  out.persistBeforeClose = check(await eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs: 60000 }), 'persist before close');
  await new Promise(r => setTimeout(r, 2000));
  for (const [name, uuid] of pages) {
    out.closed[name] = await eda.dmt_EditorControl.closeDocument(uuid + '@' + projectId);
  }
  await new Promise(r => setTimeout(r, 2000));
  out.openedProject = await eda.dmt_Project.openProject(projectId);
  out.projectReady = await eda.dmt_Project.waitForReady(projectId, 60000);

  const globalDesignators = [];
  for (const [name, uuid] of pages) {
    await open(uuid);
    const components = (await eda.sch_PrimitiveComponent.getAll()) || [];
    const parts = components.filter(c => c.componentType === 'part');
    const designators = parts.map(c => c.designator).sort((a, b) => String(a).localeCompare(String(b), undefined, { numeric: true }));
    globalDesignators.push(...designators);
    out.pages[name] = {
      partCount: parts.length,
      designators,
      flags: components.filter(c => c.componentType === 'netflag' && ['PA_OUT', 'PA2_OUT', 'PA_EN', 'PA2_VGG', '7V2', '7V2_PA'].includes(c.net)).map(c => ({ primitiveId: c.primitiveId, net: c.net, x: c.x, y: c.y, rotation: c.rotation })),
      wireCount: ((await eda.sch_PrimitiveWire.getAll()) || []).length
    };
    if (name === 'P23') {
      const texts = (await eda.sch_PrimitiveText.getAll()) || [];
      out.pages[name].notes = texts.map(t => typeof t.getState_Content === 'function' ? t.getState_Content() : (t.content || t.text)).filter(Boolean);
    }
  }
  const counts = {};
  for (const d of globalDesignators) counts[d] = (counts[d] || 0) + 1;
  out.duplicateDesignators = Object.entries(counts).filter(([, n]) => n > 1);
  out.expectedCounts = {
    P21: out.pages.P21.partCount === 44,
    P22: out.pages.P22.partCount === 25,
    P23: out.pages.P23.partCount === 23,
    unique: out.duplicateDesignators.length === 0
  };
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r13_online_reopen', 'Protel2');
  out.netlist = await file.text();
  out.persistAfterReopen = check(await eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs: 60000 }), 'persist after reopen');
} catch (e) {
  out.fatal = err(e);
  try { await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (_) {}
}
return out;
