const projectId='d68c5dab861e46ecb125114904b982b4', schematicName='Schematic1', pageName='P24_MAINBOARD';
const id={projectId,schematicName,pageName};
const tab=await eda.dmt_EditorControl.openDocument('45a2954c3a21517d');
await eda.dmt_EditorControl.waitForDocumentReady(tab||'45a2954c3a21517d',30000);
const check=(r,l)=>{if(!r||r.ok===false)throw new Error(l+': '+JSON.stringify(r&&r.error));return r;};
const out={removedLabels:[],removedWires:0,addedWires:0,addedLabels:[]};

// snapshot netlist BEFORE
const f0=await eda.sch_ManufactureData.getNetlistFile('Protel2');
const nl0=f0.text();

// wire/label ids
const SS_OLD='2504f37f2f7fee70';
const wiresNow=await eda.sch_PrimitiveWire.getAll();
const attrsNow=await eda.sch_PrimitiveAttribute.getAll();
const wireIds=new Set(wiresNow.map(w=>w.primitiveId));

// 1) remove net labels targeted for reposition (and SS label before wire removal)
const targets=['d6e26bffaac52d07','ccaeb104cedcf4f3','c9dd00c74e22dbe3','e0c829a31fd4e939','2504f37f2f7fee70','eccf03a34dfa41af'];
for(const a of (attrsNow||[])){
  if(a.key==='Name' && targets.includes(a.parentPrimitiveId) && wireIds.has(a.parentPrimitiveId)){
    check(await eda.sch_SourcePrimitiveAttribute.removeNetLabel({...id,primitiveId:a.primitiveId}),'rm label '+a.parentPrimitiveId.slice(0,8));
    out.removedLabels.push(a.parentPrimitiveId.slice(0,8));
  }
}
// 2) reroute SS branch: drop at x=570 (was 590) to make room; label goes vertical there
check(await eda.sch_SourcePrimitiveWire.remove({...id,primitiveId:SS_OLD}),'rm SS wire');
out.removedWires++;
const ssNew=check(await eda.sch_SourcePrimitiveWire.add({...id,line:[555,425,570,425,570,560,610,560]}),'add SS wire');
out.addedWires++;
const ssNewId=ssNew.value.primitiveId;

// 3) consistency, then re-add labels at clean spots
await eda.sch_Document.waitForAllDocsConsistent();
async function NL(wireId,net,x,y,rot){const r=check(await eda.sch_SourcePrimitiveAttribute.addNetLabel({...id,primitiveId:wireId,net,x,y,rotation:rot||0}),'label '+net);out.addedLabels.push(net+'@'+x+','+y+(rot?'r'+rot:''));return r;}
await NL('d6e26bffaac52d07','BAT_SYS',250,415,0);       // trunk far-left end, empty zone
await NL('c9dd00c74e22dbe3','SW_3V6',637,405,0);        // right portion of SW run
await NL('e0c829a31fd4e939','BST_3V6',606,415,0);       // right portion, clears U5 pin numbers
await NL(ssNewId,'SS_3V6',570,490,90);                  // vertical on the long drop
await NL('eccf03a34dfa41af','3V6',810,480,0);           // between L40 drop and C83, clear of cap values
await NL('ccaeb104cedcf4f3','BAT_SYS',485,425,90);      // keep vertical VIN label but ON pin; will verify render

await eda.sch_Document.waitForAllDocsConsistent();
// 4) ERC
const erc=await eda.sch_Drc.check(false,false,true);
const errs=(erc||[]).filter(e=>e.type==='error');
// 5) netlist AFTER
const f1=await eda.sch_ManufactureData.getNetlistFile('Protel2');
const nl1=f1.text();
return JSON.stringify({...out, ercErrors:errs.length, ercErrDetail:errs.slice(0,5), nl0, nl1});
