import sys, json
sys.path.insert(0,'eda-work')
import eda_local
eda_local.SID='4d69f8fe-9408-46fc-8279-e18410ff7a00'
code = r'''
const eda = require('eda');
const PID='5da3c7180c2b4eb09df36a0045f82e65';
const SCH='SCH_Handheld_Mainboard';
const P2='c6d0621ca8032a81';
async function main(){
  // 1) 工程是否可访问
  const docs = await eda.sch_Document.getAll(PID, SCH);
  console.log('DOCS', JSON.stringify(docs.map(d=>({n:d.name,u:d.uuid}))));
  // 2) P2 导线
  const wires = await eda.sch_Document.open(PID, SCH, P2).then(()=>eda.sch_PrimitiveWire.getAll());
  console.log('P2_WIRES', wires.length);
  // 3) P2 属性(标签)
  const attrs = await eda.sch_PrimitiveAttribute.getAll();
  console.log('P2_ATTRS', attrs.length);
  await eda.sch_Document.close(PID, SCH, P2);
}
main().catch(e=>{console.log('ERR', e.message||e); process.exit(1);});
'''
open('eda-work/case7_r82_probe.js','w').write(code)
r = eda_local.run(code_file='eda-work/case7_r82_probe.js', timeout=120)
print(r[-3000:] if isinstance(r,str) else r)
