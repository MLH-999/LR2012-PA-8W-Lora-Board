const keys = ['CL10C8R0JB8NNNC', 'CC0603JRNPO9BN8R0', 'GRM1885C1H8R0D', '8pF 50V 0603 C0G', 'GRM31CR61H475KA12L', 'CL31B475KAHNNNE', '4.7uF 50V 1206', 'GRM32ER61H475KA12L'];
const out = {};
for (const key of keys) {
  try {
    const r = await eda.lib_Device.search(key, undefined, undefined, undefined, 15, 1);
    const list = r && (r.list || r.items || r.result) || r || [];
    out[key] = Array.isArray(list) ? list.map(d => ({ name: d.name, uuid: d.uuid, libraryUuid: d.libraryUuid, footprintName: d.footprintName, symbol: d.symbol, footprint: d.footprint })) : r;
  } catch (e) { out[key] = { error: String(e && e.message || e) }; }
}
return out;
