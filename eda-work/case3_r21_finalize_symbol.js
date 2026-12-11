const projectId = 'd68c5dab861e46ecb125114904b982b4';
const symbolUuid = 'ae905844c11b7a50';
const out = {};
try {
  out.tabId = await eda.lib_Symbol.openInEditor(symbolUuid, projectId);
  out.ready = await eda.dmt_EditorControl.waitForDocumentReady(out.tabId, 30000);
  if (!out.ready) throw new Error('symbol editor not ready');
  await eda.sch_PrimitivePin.modify('p15', { x: 50, y: -105, pinNumber: '33', noConnected: false });
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await new Promise(r => setTimeout(r, 1000));
  const candidate = String(await eda.lib_Symbol.getDocumentSource(symbolUuid, projectId) || '');
  out.candidate = candidate;
  const pinLine = candidate.split('\n').find(l => l.includes('"type":"PIN"') && l.includes('"id":"p15"'));
  const nameLine = candidate.split('\n').find(l => l.includes('"key":"Pin Name"') && l.includes('"parentId":"p15"'));
  const numberLine = candidate.split('\n').find(l => l.includes('"key":"Pin Number"') && l.includes('"parentId":"p15"'));
  const typeLine = candidate.split('\n').find(l => l.includes('"key":"Pin Type"') && l.includes('"parentId":"p15"'));
  const ncLine = candidate.split('\n').find(l => l.includes('"key":"NO_CONNECT"') && l.includes('"parentId":"p15"'));
  out.checks = {
    pinGeometry: !!pinLine && pinLine.includes('"x":50,"y":105,"length":15,"rotation":90'),
    nameGeometry: !!nameLine && nameLine.includes('"x":52,"y":86,"rotation":90') && nameLine.includes('"value":"GND(EP)"'),
    numberGeometry: !!numberLine && numberLine.includes('"x":48,"y":104,"rotation":90') && numberLine.includes('"value":"33"'),
    typeGeometry: !!typeLine && typeLine.includes('"x":50,"y":105,"rotation":0'),
    noConnectMarkerAbsent: !ncLine || ncLine.includes('"value":"no"')
  };
  if (Object.values(out.checks).some(v => !v)) throw new Error('Combined EP source checks failed; not saving');
  out.saved = await eda.sch_Document.save();
  if (!out.saved) throw new Error('Symbol save returned false');
  await new Promise(r => setTimeout(r, 2000));
  out.source = String(await eda.lib_Symbol.getDocumentSource(symbolUuid, projectId) || '');
  out.pass = true;
} catch (e) {
  out.fatal = String(e && (e.stack || e.message) || e);
  out.pass = false;
}
return out;
