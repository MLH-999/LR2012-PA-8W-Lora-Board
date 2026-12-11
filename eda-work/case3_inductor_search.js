const keys = ['18nH', '47nH', 'LQW18AN18N', '1812SMS-47N', '47nH 4A', '47nH 1206', '47nH 1210', '47nH 1812'];
const out = {};
for (const key of keys) {
  try {
    const r = await eda.lib_Device.search(key, undefined, undefined, undefined, 30, 1);
    const list = r && (r.list || r.items || r.result) || r || [];
    out[key] = Array.isArray(list) ? list.map(d => ({
      name: d.name, uuid: d.uuid, libraryUuid: d.libraryUuid, footprintName: d.footprintName,
      symbol: d.symbol, footprint: d.footprint, description: d.description,
      attributes: d.attributes, properties: d.properties, subPartName: d.subPartName
    })) : r;
  } catch (e) {
    out[key] = { error: String(e && e.message || e) };
  }
}
return out;
