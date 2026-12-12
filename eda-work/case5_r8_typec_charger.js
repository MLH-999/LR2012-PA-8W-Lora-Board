const projectId = '5da3c7180c2b4eb09df36a0045f82e65';
const schematicName = 'SCH_Handheld_Mainboard';
const pageName = 'P1_CHARGER';
const project = await eda.dmt_Project.getCurrentProjectInfo();
if (!project || project.uuid !== projectId) throw new Error('Unexpected project');
const tabId = await eda.dmt_EditorControl.openDocument('1643c4caa4ecc645');
await eda.dmt_EditorControl.waitForDocumentReady(tabId, 30000);
const reserved = new Set(['Symbol','SymbolName','Device','DeviceName','Devices','Footprint','FootprintName','Footprints','Unique ID']);
async function getPart(designator) {
  const r = await eda.sch_SourcePrimitiveComponent.get({projectId,schematicName,pageName,designator});
  return r && r.value ? r.value : r;
}
async function setValue(designator, value) {
  const part = await getPart(designator);
  const properties = {};
  for (const [k,v] of Object.entries(part.properties || {})) if (!reserved.has(k)) properties[k] = v;
  properties.Value = value;
  await eda.sch_SourcePrimitiveComponent.update({projectId,schematicName,pageName,primitiveId:part.primitiveId,properties});
}
await setValue('R4','90.9K');
await setValue('R6','NC');
const added = {};
added.USB1 = await eda.sch_SourcePrimitiveComponent.add({projectId,schematicName,pageName,libraryUuid:'0819f05c4eef4c71ace90d822a990e87',name:'TYPE-C 6P(073)',x:1030,y:250,designator:'USB1',rotation:0});
for (const [designator,y] of [['R20',190],['R21',310]]) {
  added[designator] = await eda.sch_SourcePrimitiveComponent.add({projectId,schematicName,pageName,libraryUuid:projectId,name:'Res_0603',x:820,y,designator,rotation:0,properties:{Value:'5.1K'}});
}
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
async function stub(part, pinNumber, net) {
  const pin = part.pins.find(p => String(p.pinNumber) === String(pinNumber));
  if (!pin) throw new Error('Missing pin ' + part.designator + '.' + pinNumber);
  const direction = pin.x >= part.x ? 1 : -1;
  const end = [pin.x + direction * 20, pin.y];
  await eda.sch_SourcePrimitiveWire.add({projectId,schematicName,pageName,line:[[pin.x,pin.y],end]});
  await eda.sch_SourcePrimitiveComponent.addNetFlag({projectId,schematicName,pageName,type:net==='GND'?'Ground':'Power',net,x:end[0],y:end[1],rotation:0});
}
const usb = await getPart('USB1');
for (const p of ['A9','B9']) await stub(usb,p,'VIN');
for (const p of ['A12','B12','7']) await stub(usb,p,'GND');
await stub(usb,'A5','USB_CC1');
await stub(usb,'B5','USB_CC2');
await stub(usb,'A6','USB_DP');
await stub(usb,'A7','USB_DM');
for (const [designator,cc] of [['R20','USB_CC1'],['R21','USB_CC2']]) {
  const r = await getPart(designator);
  await stub(r,'1',cc);
  await stub(r,'2','GND');
}
const charger = await getPart('U1');
await stub(charger,'2','USB_DP');
await stub(charger,'1','USB_DM');
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
const erc = await eda.sch_Drc.check(false,false,true);
const file = await eda.sch_ManufactureData.getNetlistFile('case5_r8_typec_charger','Protel2');
return {added,values:{R4:(await getPart('R4')).properties.Value,R6:(await getPart('R6')).properties.Value},erc,netlist:await file.text()};
