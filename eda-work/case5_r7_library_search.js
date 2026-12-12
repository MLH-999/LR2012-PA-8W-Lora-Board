const queries = ['0402WGF1002TCE','TPS62933F','STM32F103C8T6','TLV75533P','AO4407A','S8050','8MHz 3225','TYPE-C 6P(073)','Header1X8','Header1X2'];
const out = {};
for (const q of queries) {
  try {
    const r = await eda.lib_Device.search(q, undefined, undefined, undefined, 5, 1);
    out[q] = (r || []).map(x => ({name:x.name,uuid:x.uuid,libraryUuid:x.libraryUuid,supplierId:x.supplierId,symbol:x.symbol,footprint:x.footprint}));
  } catch (e) { out[q] = {error:String(e)}; }
}
return out;
