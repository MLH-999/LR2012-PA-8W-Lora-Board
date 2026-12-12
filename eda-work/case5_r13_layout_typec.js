const projectId='5da3c7180c2b4eb09df36a0045f82e65';
const schematicName='SCH_Handheld_Mainboard';
const pageName='P1_CHARGER';
const id={projectId,schematicName,pageName};
const out={removedWires:[],removedFlags:[],added:[]};
const check=(r,label)=>{if(r&&r.ok===false)throw new Error(label+': '+JSON.stringify(r.error));return r;};
const project=await eda.dmt_Project.getCurrentProjectInfo();if(!project||project.uuid!==projectId)throw new Error('Unexpected project');
const tabId=await eda.dmt_EditorControl.openDocument('1643c4caa4ecc645');await eda.dmt_EditorControl.waitForDocumentReady(tabId,30000);await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
const wireIds=['1882f6e3ec45dc16','6b76491bd70a59bd','cfd899f1c600993a','b396b5f020a94f7a','be8ea535f4e68d73','bda5c6df7ef00f8b','c517f0d8d4c229ef','b2eab4888ae5d712','751518ce7bfa3c78','c40de46697070b2a','fb6ba0c838da6f83','1807401350076eb6','ea5c901c95ea00a4','7adfe79c3f06f514','235d925983db8aa8','39e804e4999be2db','b86e8c9ab51c4c08','4d12bc5ef4ef8d43'];
const flagIds=['9005bda64d659b13','7a033cc2f576585e','6c7b42507e7001e4','ca8487be5c5884cf','c68732b703fb591d','da0b49f8eca7446e','ae8b677391e7f57b','a058d4e75bb5e590','f494558493063dce','7a07b9bb89d03617','19f72bc8a84238d2','8d0db521f9e5cf60','d51b2ba8c69c2056','d5249d4f421b5de7','9f0eac53bfea615c','a30be3e9a82ac87a','08a37c2d2ca4db8f','1c453b2a946a832d'];
const liveW=(await eda.sch_PrimitiveWire.getAll())||[];for(const primitiveId of wireIds)if(liveW.some(w=>w.primitiveId===primitiveId)){check(await eda.sch_SourcePrimitiveWire.remove({...id,primitiveId}),'remove wire');out.removedWires.push(primitiveId);}
const liveC=(await eda.sch_PrimitiveComponent.getAll())||[];for(const primitiveId of flagIds)if(liveC.some(c=>c.primitiveId===primitiveId)){check(await eda.sch_SourcePrimitiveComponent.removeNetFlag({...id,primitiveId}),'remove flag');out.removedFlags.push(primitiveId);}
for(const designator of ['USB1','R20','R21']){const r=await eda.sch_SourcePrimitiveComponent.get({...id,designator});if(r&&r.value)check(await eda.sch_SourcePrimitiveComponent.remove({...id,primitiveId:r.value.primitiveId}),'remove '+designator);}
await eda.sch_SourcePrimitiveComponent.add({...id,libraryUuid:'0819f05c4eef4c71ace90d822a990e87',name:'TYPE-C-31-M-12',x:1090,y:520,designator:'USB1',rotation:0});
for(const [designator,y] of [['R20',330],['R21',530]])await eda.sch_SourcePrimitiveComponent.add({...id,libraryUuid:projectId,name:'Res_0603',x:650,y,designator,rotation:0,properties:{Value:'5.1K'}});
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
async function getPart(designator){const r=await eda.sch_SourcePrimitiveComponent.get({...id,designator});if(!r||!r.value)throw new Error('Missing '+designator);return r.value;}
async function stub(part,pinNumber,net){const pin=part.pins.find(p=>String(p.pinNumber)===String(pinNumber));if(!pin)throw new Error('Missing '+part.designator+'.'+pinNumber);const direction=pin.x>=part.x?1:-1;const end=[pin.x+direction*20,pin.y];check(await eda.sch_SourcePrimitiveWire.add({...id,line:[[pin.x,pin.y],end]}),'wire');check(await eda.sch_SourcePrimitiveComponent.addNetFlag({...id,type:net==='GND'?'Ground':'Power',net,x:end[0],y:end[1],rotation:0}),'flag');out.added.push({part:part.designator,pin:pinNumber,net,end});}
const usb=await getPart('USB1');const netForPin=p=>{const n=String(p.pinName||'').toUpperCase();if(n==='VBUS')return'VIN';if(['GND','EH','SHIELD'].includes(n))return'GND';if(n==='CC1')return'USB_CC1';if(n==='CC2')return'USB_CC2';if(['DP1','DP2','D+','DP'].includes(n))return'USB_DP';if(['DN1','DN2','D-','DM'].includes(n))return'USB_DM';return null;};
for(const p of usb.pins){const net=netForPin(p);if(net)await stub(usb,p.pinNumber,net);}for(const [d,cc]of[['R20','USB_CC1'],['R21','USB_CC2']]){const r=await getPart(d);await stub(r,'1',cc);await stub(r,'2','GND');}
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});await eda.dmt_EditorControl.openDocument('1643c4caa4ecc645');
out.erc=await eda.sch_Drc.check(false,false,true);const file=await eda.sch_ManufactureData.getNetlistFile('case5_r13_typec_layout','Protel2');out.netlist=await file.text();out.saved=await eda.sch_Document.save();return out;
