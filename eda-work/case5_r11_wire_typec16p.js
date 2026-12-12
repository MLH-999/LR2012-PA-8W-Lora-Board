const projectId='5da3c7180c2b4eb09df36a0045f82e65';
const schematicName='SCH_Handheld_Mainboard';
const pageName='P1_CHARGER';
const id={projectId,schematicName,pageName};
const out={added:[],readback:{}};
const check=(r,label)=>{if(r&&r.ok===false)throw new Error(label+': '+JSON.stringify(r.error));return r;};
const project=await eda.dmt_Project.getCurrentProjectInfo();
if(!project||project.uuid!==projectId)throw new Error('Unexpected project');
const tabId=await eda.dmt_EditorControl.openDocument('1643c4caa4ecc645');
await eda.dmt_EditorControl.waitForDocumentReady(tabId,30000);
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
async function getPart(designator){const r=await eda.sch_SourcePrimitiveComponent.get({...id,designator});if(!r||!r.value)throw new Error('Missing '+designator);return r.value;}
async function stub(part,pinNumber,net){
  const pin=part.pins.find(p=>String(p.pinNumber)===String(pinNumber));
  if(!pin)throw new Error('Missing pin '+part.designator+'.'+pinNumber);
  const direction=pin.x>=part.x?1:-1;
  const end=[pin.x+direction*20,pin.y];
  check(await eda.sch_SourcePrimitiveWire.add({...id,line:[[pin.x,pin.y],end]}),'wire '+part.designator+'.'+pinNumber);
  check(await eda.sch_SourcePrimitiveComponent.addNetFlag({...id,type:net==='GND'?'Ground':'Power',net,x:end[0],y:end[1],rotation:0}),'flag '+net);
  out.added.push({part:part.designator,pin:pinNumber,net,end});
}
const usb=await getPart('USB1');
const netForPin=p=>{
  const n=String(p.pinName||'').toUpperCase();
  if(n==='VBUS')return'VIN';
  if(n==='GND'||n==='EH'||n==='SHIELD')return'GND';
  if(n==='CC1')return'USB_CC1';
  if(n==='CC2')return'USB_CC2';
  if(n==='DP1'||n==='DP2'||n==='D+'||n==='DP')return'USB_DP';
  if(n==='DN1'||n==='DN2'||n==='D-'||n==='DM')return'USB_DM';
  return null;
};
for(const p of usb.pins){const net=netForPin(p);if(net)await stub(usb,p.pinNumber,net);}
for(const [designator,cc] of [['R20','USB_CC1'],['R21','USB_CC2']]){const r=await getPart(designator);await stub(r,'1',cc);await stub(r,'2','GND');}
const charger=await getPart('U1');await stub(charger,'2','USB_DP');await stub(charger,'1','USB_DM');
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
await eda.dmt_EditorControl.openDocument('1643c4caa4ecc645');
for(const d of ['USB1','R4','R6','R20','R21']){const p=await getPart(d);out.readback[d]={value:p.properties.Value,device:p.properties.Device,footprint:p.properties.Footprint,pins:p.pins};}
out.erc=await eda.sch_Drc.check(false,false,true);
const file=await eda.sch_ManufactureData.getNetlistFile('case5_r11_typec16p_wired','Protel2');out.netlist=await file.text();
out.saved=await eda.sch_Document.save();
return out;
