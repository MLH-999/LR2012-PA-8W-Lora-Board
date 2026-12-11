const projectId = 'd68c5dab861e46ecb125114904b982b4';
const pages = [['P21','87d3349289e30d13'], ['P22','8176075c0e165cd6'], ['P23','8dffb45725eac925']];
const id23 = { projectId, schematicName: 'Schematic1', pageName: 'P23' };
const out = { pages: {}, inductors: {}, errors: [] };
const err = e => String(e && (e.stack || e.message) || e);
const check = (r, label) => { if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error)); return r; };
const open = async uuid => {
  const tab = await eda.dmt_EditorControl.openDocument(uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || uuid, 30000);
  await new Promise(r => setTimeout(r, 1200));
};
try {
  await open('8dffb45725eac925');
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  out.saved = await eda.sch_Document.save();
  out.persistBeforeClose = check(await eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs: 60000 }), 'persist before close');
  await new Promise(r => setTimeout(r, 1500));
  out.closed = await eda.dmt_EditorControl.closeDocument('8dffb45725eac925@' + projectId);
  await new Promise(r => setTimeout(r, 1500));
  out.openedProject = await eda.dmt_Project.openProject(projectId);
  out.projectReady = await eda.dmt_Project.waitForReady(projectId, 60000);
  const globalDesignators = [];
  for (const [name, uuid] of pages) {
    await open(uuid);
    const comps = (await eda.sch_PrimitiveComponent.getAll()) || [];
    const parts = comps.filter(c => c.componentType === 'part');
    const designators = parts.map(c => c.designator).sort((a,b) => String(a).localeCompare(String(b), undefined, { numeric: true }));
    globalDesignators.push(...designators);
    out.pages[name] = { partCount: parts.length, designators, wireCount: ((await eda.sch_PrimitiveWire.getAll()) || []).length };
    if (name === 'P23') {
      const texts = (await eda.sch_PrimitiveText.getAll()) || [];
      out.notes = texts.map(t => typeof t.getState_Content === 'function' ? t.getState_Content() : (t.content || t.text)).filter(Boolean);
      for (const designator of ['L31','L32']) {
        const source = check(await eda.sch_SourcePrimitiveComponent.get({ ...id23, designator }), 'read reopened ' + designator);
        const canvas = comps.find(c => c.designator === designator);
        out.inductors[designator] = { source: source.value, canvas };
      }
    }
  }
  const counts = {};
  for (const d of globalDesignators) counts[d] = (counts[d] || 0) + 1;
  out.duplicateDesignators = Object.entries(counts).filter(([,n]) => n > 1);
  const expected = {
    L31: { model: 'LQW18AN18NG80D', supplierId: 'C1330613', value: '18nH', x: 850, y: 300, footprint: 'IND-SMD_L1.6-W0.8-1', pins: [[830,300],[870,300]] },
    L32: { model: 'XR1111SQ-47NJLC', supplierId: 'C42418211', value: '47nH', x: 600, y: 650, footprint: 'IND-SMD_L3.3-W2.7', pins: [[580,650],[620,650]] }
  };
  out.expectedCounts = { P21: out.pages.P21.partCount === 44, P22: out.pages.P22.partCount === 25, P23: out.pages.P23.partCount === 23, unique: out.duplicateDesignators.length === 0 };
  for (const [designator, e] of Object.entries(expected)) {
    const actual = out.inductors[designator];
    const pins = actual.source.pins.map(p => [p.x,p.y]).sort((a,b) => a[0]-b[0]);
    out.inductors[designator].pass = actual.canvas.component.name === e.model && actual.canvas.supplierId === e.supplierId && actual.source.properties.Value === e.value && actual.source.x === e.x && actual.source.y === e.y && actual.canvas.footprint.name === e.footprint && JSON.stringify(pins) === JSON.stringify(e.pins);
    if (!out.inductors[designator].pass) throw new Error('Reopened inductor mismatch: ' + designator);
  }
  if (!Object.values(out.expectedCounts).every(Boolean)) throw new Error('Page count or duplicate designator regression');
  if (out.notes.some(t => t.includes('漆包线') || t.includes('内径') || t.includes('匝'))) throw new Error('Winding note returned after reopen');
  await open('8dffb45725eac925');
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r19_online_reopen', 'Protel2');
  out.netlist = await file.text();
} catch (e) {
  out.fatal = err(e);
  try { await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (_) {}
}
return out;
