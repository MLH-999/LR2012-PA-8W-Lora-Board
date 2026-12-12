// 案例6 R44: 重放电量灯电路全部命名线（云端导线丢失后的纯净重建，几何经 r18b/r19 网表验证）
const projectId='5da3c7180c2b4eb09df36a0045f82e65',schematicName='SCH_Handheld_Mainboard';
const P5={projectId,schematicName,pageName:'P5_MODULES'};
const P4={projectId,schematicName,pageName:'P4_MCU_HMI'};
const check=(r,l)=>{if(r&&r.ok===false)throw new Error(l+': '+JSON.stringify(r.error));return r;};
let tab=await eda.dmt_EditorControl.openDocument('dd91f168753a1550');
await eda.dmt_EditorControl.waitForDocumentReady(tab||'dd91f168753a1550',30000);
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});

// 目标几何: [页, 线(可多折点), 网名]
const W=[
 // U8 左右扇出
 ['P5',[[95,760],[55,760]],'BAT_LED1'],
 ['P5',[[95,750],[55,750]],'BAT_LED2'],
 ['P5',[[95,740],[55,740]],'BAT_LED3'],
 ['P5',[[95,730],[55,730]],'MCU-GND'],
 ['P5',[[165,730],[205,730]],'BAT_LED4'],
 ['P5',[[165,740],[205,740]],'OLED_SCL'],
 ['P5',[[165,750],[205,750]],'OLED_SDA'],
 ['P5',[[165,760],[205,760]],'P3V3'],
 // 通道1 LED4 (lx=370, rx=240)
 ['P5',[[260,715],[290,715]],'BAT_LED1'],
 ['P5',[[220,715],[220,755]],'BAT_LED1_A'],
 ['P5',[[390,770],[360,770]],'BAT_LED1_A'],
 ['P5',[[320,770],[350,770]],'MCU-GND'],
 // 通道2 LED5 (lx=610, rx=480) — r18 修复版: 阳极 L 走线
 ['P5',[[500,715],[530,715]],'BAT_LED2'],
 ['P5',[[460,715],[460,755]],'BAT_LED2_A'],
 ['P5',[[460,755],[630,755],[630,770]],'BAT_LED2_A'],
 ['P5',[[560,770],[590,770]],'MCU-GND'],
 // 通道3 LED6 (lx=850, rx=720)
 ['P5',[[740,715],[770,715]],'BAT_LED3'],
 ['P5',[[700,715],[700,755]],'BAT_LED3_A'],
 ['P5',[[870,770],[840,770]],'BAT_LED3_A'],
 ['P5',[[800,770],[830,770]],'MCU-GND'],
 // 通道4 LED7 (lx=1090, rx=960)
 ['P5',[[980,715],[1010,715]],'BAT_LED4'],
 ['P5',[[940,715],[940,755]],'BAT_LED4_A'],
 ['P5',[[1110,770],[1080,770]],'BAT_LED4_A'],
 ['P5',[[1040,770],[1070,770]],'MCU-GND'],
 // P4: SW3-3 接地
 ['P4',[[680,300],[695,300]],'MCU-GND'],
];
const idOf=p=>p==='P5'?P5:P4;
const uuidOf=p=>p==='P5'?'dd91f168753a1550':'c55c15acd9947f77';
const sig=a=>a.flat().join(',');
const added=[],skipped=[];
for(const [pg,line,net] of W){
  const t2=await eda.dmt_EditorControl.openDocument(uuidOf(pg));
  await eda.dmt_EditorControl.waitForDocumentReady(t2||uuidOf(pg),30000);
  const exist=(await eda.sch_PrimitiveWire.getAll())||[];
  const s=new Set();
  for(const w of exist){const a=w.line||[];for(let i=0;i+3<a.length;i+=2){s.add(a[i]+','+a[i+1]+','+a[i+2]+','+a[i+3]);s.add(a[i+2]+','+a[i+3]+','+a[i]+','+a[i+1]);}}
  let dup=false;
  for(let i=0;i+1<line.length;i++){const k=line[i][0]+','+line[i][1]+','+line[i+1][0]+','+line[i+1][1];if(s.has(k)){dup=true;break;}}
  if(dup){skipped.push(net+'@'+pg);continue;}
  check(await eda.sch_SourcePrimitiveWire.add({...idOf(pg),line,net}),'add '+net+'@'+pg);
  added.push(net+'@'+pg);
}
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:60000});
const erc=await eda.sch_Drc.check(false,false,true);
const f=await eda.sch_ManufactureData.getNetlistFile('case6_r44_named','Protel2');
const netlist=await f.text();
return JSON.stringify({added,skipped,ercErr:erc.filter(d=>d.type==='error').length,netlistLen:netlist.length});
