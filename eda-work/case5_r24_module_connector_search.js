const out={};
const queries=['Header1X2','2.00mm 1x2P 排针','1x2P 2mm 排针','U.FL-R-SMT','U.FL','IPEX','C9900008949','Header1X8'];
for(const q of queries){
  const r=await eda.lib_Device.search(q,undefined,undefined,undefined,12,1);
  out[q]=(r||[]).map(x=>({uuid:x.uuid,libraryUuid:x.libraryUuid,name:x.name,description:x.description,supplierId:x.supplierId,manufacturerId:x.manufacturerId,symbolName:x.symbolName,footprintName:x.footprintName,symbolUuid:x.symbolUuid,footprintUuid:x.footprintUuid,otherProperty:x.otherProperty}));
}
return out;
