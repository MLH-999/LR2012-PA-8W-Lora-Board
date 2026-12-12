const queries=[
'0603 0.5R 1%','0603WAF5101T5E','0603WAF1001T5E','0603WAF9092T5E','0603WAF1203T5E','0603WAF1003T5E','0603WAF5102T5E','0603WAF6802T5E','0603WAF1002T5E','0603WAF8002T5E','0603WAF3502T5E','0603WAF2202T5E','0603WAF3302T5E','0603WAF4701T5E',
'CL10A106MA8NRNC','CL10C226MA8NRNC','CL10B104KB8NNNC','CL10A105KA8NNNC','CL10B102KB8NNNC',
'CL31B106KAHNNNE','CL21B104KBCNNNC','CL31B226KAHNNNE','CL21B333KBANNNC','CL31B226MAHNNNE','CL21A105KPFNNNE','CL31A475KPFNNNE','CL21C120JBANNNC','CL21A106KOQNNNE'
];const out={};
for(const q of queries){const r=await eda.lib_Device.search(q,undefined,undefined,undefined,8,1);out[q]=(r||[]).map(x=>({name:x.name,supplierId:x.supplierId,manufacturer:x.manufacturer,manufacturerId:x.manufacturerId,description:x.description,footprintName:x.footprintName,otherProperty:x.otherProperty}));}return out;
