const projectId = 'd68c5dab861e46ecb125114904b982b4';
const pageUuid = '8dffb45725eac925';
const out = { errors: [] };
const err = e => { try { return JSON.stringify(e); } catch (_) { return String(e && e.message || e); } };
const check = (r, label) => { if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error)); return r; };
const open = async () => {
  const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || pageUuid, 30000);
  await new Promise(r => setTimeout(r, 1200));
};
try {
  await open();
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  out.saved = await eda.sch_Document.save();
  out.persistBeforeClose = check(await eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs: 60000 }), 'persist before close');
  await new Promise(r => setTimeout(r, 1500));
  out.closed = await eda.dmt_EditorControl.closeDocument(pageUuid + '@' + projectId);
  await new Promise(r => setTimeout(r, 1500));
  out.openedProject = await eda.dmt_Project.openProject(projectId);
  out.projectReady = await eda.dmt_Project.waitForReady(projectId, 60000);
  await open();
  const comps = (await eda.sch_PrimitiveComponent.getAll()) || [];
  out.partCount = comps.filter(c => c.componentType === 'part').length;
  out.designators = comps.filter(c => c.componentType === 'part').map(c => c.designator).sort((a,b) => String(a).localeCompare(String(b), undefined, { numeric: true }));
  out.layout = comps.filter(c => ['R32','C66','C67','C68'].includes(c.designator)).map(c => ({ designator: c.designator, primitiveId: c.primitiveId, x: c.x, y: c.y, rotation: c.rotation }));
  out.groundClearance = comps.filter(c => c.componentType === 'netflag' && c.net === 'GND' && (([300,380,460,510].includes(c.x) && c.y === 345) || ([300,370,450].includes(c.x) && c.y === 195) || (c.x === 530 && c.y === 220))).map(c => ({ x: c.x, y: c.y }));
  const texts = (await eda.sch_PrimitiveText.getAll()) || [];
  out.noteCount = texts.map(t => typeof t.getState_Content === 'function' ? t.getState_Content() : (t.content || t.text)).filter(Boolean).length;
  out.wireCount = ((await eda.sch_PrimitiveWire.getAll()) || []).length;
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r17_layout_reopen', 'Protel2');
  out.netlist = await file.text();
} catch (e) {
  out.fatal = err(e);
  try { await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (_) {}
}
return out;
