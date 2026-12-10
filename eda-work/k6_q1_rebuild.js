const proj = await eda.dmt_Project.getCurrentProjectInfo();
const up = proj.uuid;
const id = { projectId: up, schematicName: 'Schematic1', pageName: 'P22' };
const SYMBOL = '0583f3357f4ce7ad';
const FOOTPRINT = 'd80b682813674017a4d6257c804bebb0';
const sys = await eda.lib_LibrariesList.getSystemLibraryUuid();
const out = { project: up, system: sys };
const errText = e => String(e && e.message || e);
try {
  const s = await eda.lib_Symbol.get(SYMBOL, up);
  out.symbol = s && { name: s.name, uuid: s.uuid };
} catch (e) { out.symbolError = errText(e); }
try {
  const f = await eda.lib_Footprint.get(FOOTPRINT, sys);
  out.footprint = f && { name: f.name, uuid: f.uuid };
} catch (e) { out.footprintError = errText(e); }
if (!out.symbol || !out.footprint) return out;
let deviceUuid = null;
try { out.deletedMalformedDevice = await eda.lib_Device.delete('46a52c0ef7321a17', up); }
catch (e) { out.deleteMalformedError = errText(e); }
try {
  const found = await eda.lib_Device.search('HTL7G06S009P', up, undefined, undefined, 20, 1);
  const exact = (found || []).find(d => d.name === 'HTL7G06S009P');
  if (exact) deviceUuid = exact.uuid;
  out.existing = (found || []).map(d => ({ name: d.name, uuid: d.uuid }));
} catch (e) { out.searchError = errText(e); }
if (!deviceUuid) {
  try {
    deviceUuid = await eda.lib_Device.create(up, 'HTL7G06S009P', [], {
      symbol: { uuid: SYMBOL, libraryUuid: up },
      footprint: { uuid: FOOTPRINT, libraryUuid: sys }
    }, 'Holto HTL7G06S009P LDMOS PA SOT-89-3L', { designator: 'Q', addIntoBom: true, addIntoPcb: true });
    out.created = deviceUuid;
  } catch (e) { out.createError = errText(e); return out; }
}
try {
  const d = await eda.lib_Device.get(deviceUuid, up);
  out.device = d && { name: d.name, uuid: d.uuid, association: d.association, symbolUuid: d.symbolUuid, footprintUuid: d.footprintUuid, footprintName: d.footprintName };
} catch (e) { out.deviceError = errText(e); }
let before;
try {
  const q = await eda.sch_SourcePrimitiveComponent.get({ ...id, designator: 'Q1' });
  if (!q || !q.ok) { out.q1Before = q; return out; }
  before = q.value;
  out.q1Before = { primitiveId: before.primitiveId, designator: before.designator, properties: before.properties, pins: before.pins };
  if (before.primitiveId !== '772c268f21612e4e') { out.abort = 'Q1 primitiveId changed'; return out; }
  out.replace = await eda.sch_SourcePrimitiveComponent.replace({ ...id, primitiveId: before.primitiveId, libraryUuid: up, name: 'HTL7G06S009P' });
} catch (e) { out.replaceError = errText(e); return out; }
await new Promise(r => setTimeout(r, 2000));
try { out.consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (e) { out.consistentError = errText(e); }
try {
  const q = await eda.sch_SourcePrimitiveComponent.get({ ...id, designator: 'Q1' });
  out.q1After = q && q.ok ? { primitiveId: q.value.primitiveId, designator: q.value.designator, x: q.value.x, y: q.value.y, rotation: q.value.rotation, properties: q.value.properties, pins: q.value.pins } : q;
} catch (e) { out.q1AfterError = errText(e); }
try { await eda.dmt_EditorControl.openDocument('8176075c0e165cd6'); } catch (e) {}
try { await eda.dmt_EditorControl.waitForDocumentReady('8176075c0e165cd6', 30000); } catch (e) {}
await new Promise(r => setTimeout(r, 2000));
try { out.erc = await eda.sch_Drc.check(false, false, true); } catch (e) { out.ercError = errText(e); }
try { out.save = await eda.sch_Document.save(); } catch (e) { out.saveError = errText(e); }
return out;
