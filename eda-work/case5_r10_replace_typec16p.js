const projectId = '5da3c7180c2b4eb09df36a0045f82e65';
const schematicName = 'SCH_Handheld_Mainboard';
const pageName = 'P1_CHARGER';
const id = {projectId,schematicName,pageName};
const out = {removedWires:[],removedFlags:[],addedFlags:[],addedWires:[]};
const check = (r,label) => { if (r && r.ok === false) throw new Error(label+': '+JSON.stringify(r.error)); return r; };
const project = await eda.dmt_Project.getCurrentProjectInfo();
if (!project || project.uuid !== projectId) throw new Error('Unexpected project');
const tabId = await eda.dmt_EditorControl.openDocument('1643c4caa4ecc645');
await eda.dmt_EditorControl.waitForDocumentReady(tabId,30000);
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
const liveWires = (await eda.sch_PrimitiveWire.getAll()) || [];
const oldWireIds = ['5e257115ffe94e9e','14613b51da4d6c5d','3b951373dfdae188','79853b1d1c20b7ee','6a08d6ad44ea7580','0cb25213214518e3','542525024193a136'];
for (const primitiveId of oldWireIds) {
  if (liveWires.some(w=>w.primitiveId===primitiveId)) {
    check(await eda.sch_SourcePrimitiveWire.remove({...id,primitiveId}),'remove old USB wire');
    out.removedWires.push(primitiveId);
  }
}
const oldFlagIds = ['64a116e63e1a3a3f','4e10044cd00fa726','5357200ea2dce49e','38d0d4879bfde94f','a71d86951e68fec6','723c550f505037fd','ed98d29ffbc82f9a'];
const liveComponents = (await eda.sch_PrimitiveComponent.getAll()) || [];
for (const primitiveId of oldFlagIds) {
  if (liveComponents.some(c=>c.primitiveId===primitiveId)) {
    check(await eda.sch_SourcePrimitiveComponent.removeNetFlag({...id,primitiveId}),'remove old USB flag');
    out.removedFlags.push(primitiveId);
  }
}
const oldUsb = await eda.sch_SourcePrimitiveComponent.get({...id,designator:'USB1'});
if (oldUsb && oldUsb.value) check(await eda.sch_SourcePrimitiveComponent.remove({...id,primitiveId:oldUsb.value.primitiveId}),'remove USB 6P');
out.usb = check(await eda.sch_SourcePrimitiveComponent.add({...id,libraryUuid:'0819f05c4eef4c71ace90d822a990e87',name:'TYPE-C-31-M-12',x:1030,y:250,designator:'USB1',rotation:0}),'add USB 16P');
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
async function getPart(designator) {
  const r = await eda.sch_SourcePrimitiveComponent.get({...id,designator});
  if (!r || !r.value) throw new Error('Missing part '+designator);
  return r.value;
}
async function stub(part,pinNumber,net) {
  const pin = part.pins.find(p=>String(p.pinNumber)===String(pinNumber));
  if (!pin) throw new Error('Missing pin '+part.designator+'.'+pinNumber);
  const direction = pin.x >= part.x ? 1 : -1;
  const end = [pin.x+direction*20,pin.y];
  const wire = check(await eda.sch_SourcePrimitiveWire.add({...id,line:[[pin.x,pin.y],end]}),'add '+net+' wire');
  const flag = check(await eda.sch_SourcePrimitiveComponent.addNetFlag({...id,type:net==='GND'?'Ground':'Power',net,x:end[0],y:end[1],rotation:0}),'add '+net+' flag');
  out.addedWires.push({part:part.designator,pin:pinNumber,net,wire});
  out.addedFlags.push({part:part.designator,pin:pinNumber,net,flag});
}
const usb = await getPart('USB1');
out.usbPins = usb.pins.map(p=>({pinNumber:p.pinNumber,pinName:p.pinName,x:p.x,y:p.y}));
const netForPin = p => {
  const n = String(p.pinName||'').toUpperCase().replace(/\s/g,'');
  if (n==='VBUS') return 'VIN';
  if (n==='GND'||n==='EH'||n==='SHIELD') return 'GND';
  if (n==='CC1') return 'USB_CC1';
  if (n==='CC2') return 'USB_CC2';
  if (n==='D+'||n==='DP') return 'USB_DP';
  if (n==='D-'||n==='DM') return 'USB_DM';
  return null;
};
if (!usb.pins.some(p=>netForPin(p)==='USB_DP') || !usb.pins.some(p=>netForPin(p)==='USB_DM')) {
  out.fatal = '16P symbol does not expose recognizable D+/D- pins; no new wires were added';
  return out;
}
for (const p of usb.pins) { const net=netForPin(p); if (net) await stub(usb,p.pinNumber,net); }
for (const [designator,cc] of [['R20','USB_CC1'],['R21','USB_CC2']]) {
  const r=await getPart(designator); await stub(r,'1',cc); await stub(r,'2','GND');
}
const charger=await getPart('U1'); await stub(charger,'2','USB_DP'); await stub(charger,'1','USB_DM');
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
await eda.dmt_EditorControl.openDocument('1643c4caa4ecc645');
out.readback = {
  usb:(await getPart('USB1')).pins.map(p=>({pinNumber:p.pinNumber,pinName:p.pinName,x:p.x,y:p.y})),
  R4:(await getPart('R4')).properties.Value,
  R6:(await getPart('R6')).properties.Value,
  R20:(await getPart('R20')).properties.Value,
  R21:(await getPart('R21')).properties.Value
};
out.erc = await eda.sch_Drc.check(false,false,true);
const file=await eda.sch_ManufactureData.getNetlistFile('case5_r10_typec16p','Protel2');
out.netlist=await file.text();
out.saved=await eda.sch_Document.save();
return out;
