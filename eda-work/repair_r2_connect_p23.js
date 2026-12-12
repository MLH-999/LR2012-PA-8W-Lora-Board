const projectId='d68c5dab861e46ecb125114904b982b4',pageUuid='8dffb45725eac925';
const id={projectId,schematicName:'Schematic1',pageName:'P23'},out={added:[]};
const project=await eda.dmt_Project.getCurrentProjectInfo();if(!project||project.uuid!==projectId)throw new Error('Unexpected project');
const tab=await eda.dmt_EditorControl.openDocument(pageUuid);await eda.dmt_EditorControl.waitForDocumentReady(tab||pageUuid,30000);
const existing=(await eda.sch_PrimitiveWire.getAll())||[];
const signatures=new Set();for(const w of existing){const a=w.line||[];for(let i=0;i+3<a.length;i+=4){const s=a.slice(i,i+4);signatures.add(s.join(','));signatures.add([s[2],s[3],s[0],s[1]].join(','));}}
async function wire(x1,y1,x2,y2){const key=[x1,y1,x2,y2].join(','),rev=[x2,y2,x1,y1].join(',');if(signatures.has(key)||signatures.has(rev))return;const r=await eda.sch_SourcePrimitiveWire.add({...id,line:[[x1,y1],[x2,y2]]});if(r&&r.ok===false)throw new Error('wire '+key+' '+JSON.stringify(r.error));signatures.add(key);signatures.add(rev);out.added.push([x1,y1,x2,y2]);}
// PA_OUT -> C56 -> input shunts -> L30 -> gate; all vertices land on pins or bends.
await wire(140,400,440,400);
await wire(300,390,300,400);await wire(380,390,380,400);
await wire(480,400,545,400);
await wire(510,385,510,400);await wire(540,360,540,400);
// Input and bias capacitor/resistor ground stubs.
for(const [x,y1,y2] of [[300,350,345],[380,350,345],[510,355,345],[370,220,200],[450,215,195],[530,240,220],[300,215,195]])await wire(x,y1,x,y2);
// PA_EN gate-bias feed.
await wire(150,320,200,320);
// Drain output: L31 -> C61 shunt -> C62 -> PA2_OUT.
await wire(870,300,995,300);await wire(910,290,910,300);await wire(995,300,1030,300);
for(const [x,y1,y2] of [[710,250,230],[780,250,230],[640,235,215],[910,250,230]])await wire(x,y1,x,y2);
// 7V2 feed and local decoupling grounds.
await wire(240,650,280,650);
for(const [x,y1,y2] of [[400,600,580],[460,600,580],[520,605,580]])await wire(x,y1,x,y2);
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});await eda.dmt_EditorControl.openDocument(pageUuid);
out.erc=await eda.sch_Drc.check(false,false,true);const f=await eda.sch_ManufactureData.getNetlistFile('repair_r2_p23_connected','Protel2');out.netlist=await f.text();out.saved=await eda.sch_Document.save();return out;
