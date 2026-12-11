const projectId = 'd68c5dab861e46ecb125114904b982b4';
const pageUuid = '8dffb45725eac925';
const id23 = { projectId, schematicName: 'Schematic1', pageName: 'P23' };
const out = { searches: {}, before: {}, errors: [] };
const err = e => { try { return JSON.stringify(e); } catch (_) { return String(e && e.message || e); } };
try {
  for (const name of ['LQW18AN18NG80D', 'XR1111SQ-47NJLC', '1111SQ-47NJEC']) {
    const r = await eda.lib_Device.search(name, undefined, undefined, undefined, 5, 1);
    const list = r && (r.list || r.items || r.result) || r || [];
    out.searches[name] = Array.isArray(list) ? list.filter(d => d.name === name || d.name.startsWith(name + '_')) : r;
  }
  const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || pageUuid, 30000);
  await new Promise(r => setTimeout(r, 1000));
  for (const designator of ['L31', 'L32']) {
    const r = await eda.sch_SourcePrimitiveComponent.get({ ...id23, designator });
    out.before[designator] = r && r.value ? r.value : r;
  }
  out.canvas = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => ['L31','L32'].includes(c.designator));
  out.attributes = ((await eda.sch_PrimitiveAttribute.getAll()) || []).filter(a => out.canvas.some(c => c.primitiveId === a.parentPrimitiveId));
  out.texts = ((await eda.sch_PrimitiveText.getAll()) || []).map(t => ({
    primitiveId: typeof t.getState_PrimitiveId === 'function' ? t.getState_PrimitiveId() : t.primitiveId,
    content: typeof t.getState_Content === 'function' ? t.getState_Content() : (t.content || t.text)
  })).filter(t => t.content && (t.content.includes('L32') || t.content.includes('漆包线') || t.content.includes('匝')));
} catch (e) {
  out.fatal = err(e);
}
return out;
