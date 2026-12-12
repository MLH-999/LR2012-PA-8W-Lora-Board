const out={};
const queries=['1x2P 2.0mm 贴片','1x2P 2mm 贴片','2.0-1*2P','2.0mm 1*2P 排针','2mm 单排针 2P','2.0mm 2P 排针','2.0 2P 直针','2.0 2P 贴片排针','P=2mm 1x2P','1x02P 2mm'];
for(const q of queries){
 const r=await eda.lib_Device.search(q,undefined,undefined,undefined,20,1);
 out[q]=(r||[]).map(x=>({name:x.name,supplierId:x.supplierId,manufacturerId:x.manufacturerId,libraryUuid:x.libraryUuid,footprintName:x.footprintName,symbolName:x.symbolName,description:x.description}));
}
return out;
