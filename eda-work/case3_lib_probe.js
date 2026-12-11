const names = [
  'GRM1885C1H101JA01', 'GRM1885C1H150JA01', 'GRM1885C1H220JA01',
  'GRM1885C1H8R0JA01', 'GRM31CR61H106KA12L', 'GRM1885C1H102JA01',
  'GRM32ER61H474KA12L', 'LQW18AN5N6D00D', 'BLM31KN121SH1L',
  '0402WGF510JTCE', '0402WGF1001TCE', '0402WGF2871TCE'
];
const out = { project: await eda.dmt_Project.getCurrentProjectInfo(), search: {}, projectHtl: null };
for (const name of names) {
  try {
    const result = await eda.lib_Device.search(name, undefined, undefined, undefined, 12, 1);
    const list = result && (result.list || result.items || result.result) || result || [];
    out.search[name] = Array.isArray(list) ? list.map(d => ({
      name: d.name, uuid: d.uuid, libraryUuid: d.libraryUuid,
      symbol: d.symbol, footprintName: d.footprintName, footprint: d.footprint
    })) : result;
  } catch (e) { out.search[name] = { error: String(e && e.message || e) }; }
}
try {
  const result = await eda.lib_Device.search('HTL7G06S009P', 'd68c5dab861e46ecb125114904b982b4', undefined, undefined, 20, 1);
  const list = result && (result.list || result.items || result.result) || result || [];
  out.projectHtl = Array.isArray(list) ? list.map(d => ({ name: d.name, uuid: d.uuid, symbol: d.symbol, footprint: d.footprint })) : result;
} catch (e) { out.projectHtl = { error: String(e && e.message || e) }; }
return out;
