const projectId = 'd68c5dab861e46ecb125114904b982b4';
const out = {};
const err = e => { try { return JSON.stringify(e); } catch (_) { return String(e); } };
for (const name of ['AIR_COIL_4T_ID1.2_D0.4', 'AIR_COIL_8T_ID1.5_D0.8']) {
  out[name] = {};
  try {
    const found = await eda.lib_Device.search(name, projectId, undefined, undefined, 20, 1);
    out[name].search = found;
    const exact = (found || []).find(d => d.name === name);
    if (exact) {
      try { out[name].get = await eda.lib_Device.get(exact.uuid, projectId); }
      catch (e) { out[name].getError = err(e); }
    }
  } catch (e) { out[name].searchError = err(e); }
}
return out;
