const projectId = 'd68c5dab861e46ecb125114904b982b4';
const pages = [['P21','87d3349289e30d13'],['P22','8176075c0e165cd6'],['P23','8dffb45725eac925']];
const out = { saved: {}, closed: {}, pages: {} };
const check = (r, label) => { if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error)); return r; };
const open = async uuid => {
  const tab = await eda.dmt_EditorControl.openDocument(uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || uuid, 30000);
  await new Promise(r => setTimeout(r, 1000));
};
try {
  for (const [name, uuid] of pages) {
    await open(uuid);
    await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
    out.saved[name] = await eda.sch_Document.save();
    if (!out.saved[name]) throw new Error('Save failed for ' + name);
  }
  out.persistBeforeClose = check(await eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs: 60000 }), 'persist before close');
  await new Promise(r => setTimeout(r, 1500));
  for (const [name, uuid] of pages) out.closed[name] = await eda.dmt_EditorControl.closeDocument(uuid + '@' + projectId);
  await new Promise(r => setTimeout(r, 1500));
  out.openedProject = await eda.dmt_Project.openProject(projectId);
  out.projectReady = await eda.dmt_Project.waitForReady(projectId, 60000);
  const allDesignators = [];
  for (const [name, uuid] of pages) {
    await open(uuid);
    const components = (await eda.sch_PrimitiveComponent.getAll()) || [];
    const parts = components.filter(c => c.componentType === 'part');
    allDesignators.push(...parts.map(c => c.designator));
    out.pages[name] = {
      partCount: parts.length,
      designators: parts.map(c => c.designator).sort((a,b) => String(a).localeCompare(String(b),undefined,{numeric:true})),
      wireCount: ((await eda.sch_PrimitiveWire.getAll()) || []).length
    };
    if (name === 'P21') {
      const u3 = check(await eda.sch_SourcePrimitiveComponent.get({ projectId, schematicName: 'Schematic1', pageName: 'P21', designator: 'U3' }), 'read U3 after reopen').value;
      out.pages[name].U3 = { primitiveId: u3.primitiveId, x: u3.x, y: u3.y, rotation: u3.rotation, pinCount: u3.pins.length, pin0Count: u3.pins.filter(p => p.pinNumber === '0').length, ep: u3.pins.find(p => p.pinNumber === '33' && p.pinName === 'GND(EP)'), properties: u3.properties };
    }
    if (name === 'P23') {
      const l30 = check(await eda.sch_SourcePrimitiveComponent.get({ projectId, schematicName: 'Schematic1', pageName: 'P23', designator: 'L30' }), 'read L30 after reopen').value;
      out.pages[name].L30 = { primitiveId: l30.primitiveId, x: l30.x, y: l30.y, rotation: l30.rotation, pins: l30.pins, properties: l30.properties };
    }
  }
  const counts = {};
  for (const d of allDesignators) counts[d] = (counts[d] || 0) + 1;
  out.duplicateDesignators = Object.entries(counts).filter(([,n]) => n > 1);
  const u3 = out.pages.P21.U3;
  out.expectedCounts = {
    P21: out.pages.P21.partCount === 44,
    P22: out.pages.P22.partCount === 25,
    P23: out.pages.P23.partCount === 23,
    unique: out.duplicateDesignators.length === 0,
    U3_EP33: !!u3.ep && u3.pinCount === 33 && u3.pin0Count === 0,
    U3_geometry: u3.x === 330 && u3.y === 330 && u3.rotation === 0 && u3.ep.x === 380 && u3.ep.y === 225
  };
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r21_online_reopen', 'Protel2');
  out.netlist = await file.text();
  out.persistAfterReopen = check(await eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs: 60000 }), 'persist after reopen');
  out.pass = Object.values(out.expectedCounts).every(Boolean) && !(out.erc || []).some(e => e.type === 'error' || e.type === 'fatalError');
} catch (e) {
  out.fatal = String(e && (e.stack || e.message) || e);
  out.pass = false;
  try { await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (_) {}
}
return out;
