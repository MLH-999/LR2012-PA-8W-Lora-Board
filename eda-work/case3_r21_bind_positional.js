const projectId = 'd68c5dab861e46ecb125114904b982b4';
const symbolUuid = 'ae905844c11b7a50';
const deviceUuid = '17e42b80b998f976';
const footprintUuid = '27e3a224243496fd';
const out = {};
try {
  out.modified = await eda.lib_Device.modify(
    deviceUuid,
    projectId,
    'LR2012IMLTRT',
    [],
    {
      symbol: { uuid: symbolUuid, libraryUuid: projectId },
      footprint: { uuid: footprintUuid, libraryUuid: projectId }
    }
  );
  await new Promise(r => setTimeout(r, 1500));
  out.search = await eda.lib_Device.search('LR2012IMLTRT', projectId, undefined, undefined, 20, 1);
  out.device = (out.search || []).find(d => d.uuid === deviceUuid);
  out.pass = !!(out.modified && out.device && out.device.symbolUuid === symbolUuid && out.device.footprintUuid === footprintUuid);
  if (!out.pass) throw new Error('Positional device association readback failed');
} catch (e) {
  out.fatal = String(e && (e.stack || e.message) || e);
  out.pass = false;
}
return out;
