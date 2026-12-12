const projectId='5da3c7180c2b4eb09df36a0045f82e65',schematicName='SCH_Handheld_Mainboard',pageName='P5_MODULES',pageUuid='dd91f168753a1550';const id={projectId,schematicName,pageName},out={connections:[]};
const check=(r,l)=>{if(r&&r.ok===false)throw new Error(l+': '+JSON.stringify(r.error));return r;};const project=await eda.dmt_Project.getCurrentProjectInfo();if(!project||project.uuid!==projectId)throw new Error('Unexpected project');const tab=await eda.dmt_EditorControl.openDocument(pageUuid);await eda.dmt_EditorControl.waitForDocumentReady(tab||pageUuid,30000);
async function getPart(d){const r=await eda.sch_SourcePrimitiveComponent.get({...id,designator:d});if(!r||!r.value)throw new Error('Missing '+d);return r.value;}
async function stub(d,num,net){const part=await getPart(d),pin=part.pins.find(p=>String(p.pinNumber)===String(num));if(!pin)throw new Error('Missing '+d+'.'+num);const dir=pin.x>=part.x?1:-1,end=[pin.x+dir*20,pin.y];check(await eda.sch_SourcePrimitiveWire.add({...id,line:[[pin.x,pin.y],end]}),'wire '+d+'.'+num);check(await eda.sch_SourcePrimitiveComponent.addNetFlag({...id,type:net==='MCU-GND'?'Ground':'Power',net,x:end[0],y:end[1],rotation:0}),'flag '+net);out.connections.push({d,num:String(num),net});}
const left1=['MCU-GND','P3V3','BUSY_L','NSS_L','SPI1_SCK','SPI1_MOSI','SPI1_MISO','NRESET_L'];
const left2=['MCU-GND','MOD_L_3V6','MOD_L_7V2','DIO5_L','DIO6_L','DIO7_L','DIO8_L','MCU-GND'];
const right1=['MCU-GND','P3V3','BUSY_R','NSS_R','SPI1_SCK','SPI1_MOSI','SPI1_MISO','NRESET_R'];
const right2=['MCU-GND','MOD_R_3V6','MOD_R_7V2','DIO5_R','DIO6_R','DIO7_R','DIO8_R','MCU-GND'];
for(const[d,nets]of[['J1',left1],['J2',left2],['J8',right1],['J9',right2]]){for(let i=0;i<8;i++)await stub(d,String(i+1),nets[i]);await stub(d,'11','MCU-GND');await stub(d,'12','MCU-GND');}
for(const[d,ant]of[['J3','ANT_L'],['J10','ANT_R']]){await stub(d,'1',ant);await stub(d,'2','MCU-GND');await stub(d,'3','MCU-GND');await stub(d,'4','MCU-GND');}
for(const d of ['J4','J11'])for(const n of ['1','2','3','4'])await stub(d,n,'MCU-GND');
for(const[d,ant]of[['J12','ANT_L'],['J13','ANT_R']]){await stub(d,'1','MCU-GND');await stub(d,'2',ant);await stub(d,'3','MCU-GND');}
for(const[d,power]of[['C43','MOD_L_3V6'],['C44','MOD_L_3V6'],['C45','MOD_L_7V2'],['C46','MOD_L_7V2'],['C47','MOD_R_3V6'],['C48','MOD_R_3V6'],['C49','MOD_R_7V2'],['C50','MOD_R_7V2']]){await stub(d,'1',power);await stub(d,'2','MCU-GND');}
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});await eda.dmt_EditorControl.openDocument(pageUuid);out.erc=await eda.sch_Drc.check(false,false,true);const f=await eda.sch_ManufactureData.getNetlistFile('case5_r28_modules_wired','Protel2');out.netlist=await f.text();out.saved=await eda.sch_Document.save();return out;
