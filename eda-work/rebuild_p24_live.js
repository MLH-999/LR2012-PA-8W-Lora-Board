const id={projectId:'d68c5dab861e46ecb125114904b982b4',schematicName:'Schematic1',pageName:'P24_MAINBOARD'};
const tab=await eda.dmt_EditorControl.openDocument('45a2954c3a21517d');
await eda.dmt_EditorControl.waitForDocumentReady(tab||'45a2954c3a21517d',30000);
const check=(r,l)=>{if(!r||r.ok===false)throw new Error(l+': '+JSON.stringify(r&&r.error));return r;};
const out={wires:0,labels:0,texts:0,ids:{}};
async function W(pts){const r=check(await eda.sch_SourcePrimitiveWire.add({...id,line:pts}),'wire');out.wires++;return r.value.primitiveId;}
async function NL(pid,net,x,y,rot){check(await eda.sch_SourcePrimitiveAttribute.addNetLabel({...id,primitiveId:pid,net,x,y,rotation:rot||0}),'label '+net);out.labels++;}
// GND stubs
await W([[485,405],[485,388]]); await W([[250,455],[250,472]]); await W([[315,455],[315,472]]); await W([[380,455],[380,472]]);
await W([[610,600],[610,615]]); await W([[830,520],[830,537]]); await W([[895,520],[895,537]]); await W([[960,520],[960,537]]);
await W([[700,710],[700,727]]);
// power nets (final label-fixed geometry; trunk physically ends at EN pin, VIN at bend)
const bat=await W([[250,415],[315,415],[380,415],[485,415],[485,425]]); out.ids.bat=bat;
const sw=await W([[555,405],[640,405],[640,475],[620,475]]); out.ids.sw=sw;
const bst=await W([[555,415],[610,415],[610,435],[620,435]]); out.ids.bst=bst;
const ss=await W([[555,425],[570,425],[570,560],[610,560]]); out.ids.ss=ss;
const fb=await W([[555,435],[515,435]]); out.ids.fb=fb;
const o36=await W([[680,405],[750,405],[750,480],[830,480],[895,480],[960,480]]); out.ids.o36=o36;
await W([[700,590],[740,590]]); await W([[700,630],[740,630]]); await W([[700,670],[740,670]]);
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
// labels at the readability-fixed positions
await NL(bat,'BAT_SYS',290,415,0);
await NL(sw,'SW_3V6',637,405,0);
await NL(bst,'BST_3V6',606,415,0);
await NL(ss,'SS_3V6',570,490,90);
await NL(fb,'FB_3V6',535,435,0);
await NL(o36,'3V6',810,480,0);
// divider labels
const ws=await eda.sch_PrimitiveWire.getAll();
const find=(y)=>ws.find(w=>{const l=w.line||[];return l[1]===y&&l[0]===700;}).primitiveId;
await NL(find(590),'3V6',720,590,0);
await NL(find(630),'FB_3V6',720,630,0);
await NL(find(670),'FB_3V6',720,670,0);
// title
check(await eda.sch_SourcePrimitiveText.add({...id,text:'DCDC 3.6V 供电',x:120,y:770,rotation:0}),'title');
out.texts++;
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
const erc=await eda.sch_Drc.check(false,false,true);
let nl='';
for(let i=0;i<5;i++){
  const f=await eda.sch_ManufactureData.getNetlistFile('Protel2');
  const s=await f.text();
  const str=typeof s==='string'?s:JSON.stringify(s);
  if(str.length>100){nl=str;break;}
  await new Promise(r=>setTimeout(r,3000));
}
const save=await eda.sch_Document.save();
return JSON.stringify({out, ercErrors:(erc||[]).filter(e=>e.type==='error').length, save, nl});
