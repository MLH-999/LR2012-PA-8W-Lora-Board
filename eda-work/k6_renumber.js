const proj = await eda.dmt_Project.getCurrentProjectInfo();
const id21 = { projectId: proj.uuid, schematicName: 'Schematic1', pageName: 'P21' };
const id22 = { projectId: proj.uuid, schematicName: 'Schematic1', pageName: 'P22' };
const expected21 = {
  C2:'11pF', C4:'5.6pF', C7:'1.6pF', C8:'47pF', C9:'18pF', C10:'10pF', C11:'470pF',
  C13:'100nF', C14:'10uF', C15:'100nF', C16:'10uF', C17:'100nF', C18:'1nF', C19:'12pF',
  C20:'12pF', C21:'100nF', C22:'22pF', D3:'RCLAMP2271ZC', J_ANT:'IPEX座', J1:'半孔-左8',
  J2:'半孔-右8', J3:'ANT半孔', J4:'GND半孔', L2:'10nH', L3:'5.1nH', L4:'75nH', L5:'7.5nH',
  L6:'22nH', L7:'4.7uH', L14:'27nH', R1:'10K', R2:'20K', R3:'100K', R4:'10K',
  U3:'LR2012IMLTRT', U4:'SKY13330-397LF', Y2:'32MHz'
};
const mapping = {
  C1:'C40', C3:'C41', C5:'C42', C6:'C43', C26:'C44', C28:'C45', C29:'C46', C30:'C47', C31:'C48',
  L1:'L20', L8:'L21', L11:'L22', L12:'L23',
  R5:'R20', R6:'R21', R7:'R22', R8:'R23', R9:'R24', R10:'R25', R13:'R26'
};
const out = { mapping };
const canvasParts = async uuid => {
  try { await eda.dmt_EditorControl.openDocument(uuid); } catch (e) {}
  try { await eda.dmt_EditorControl.waitForDocumentReady(uuid, 30000); } catch (e) {}
  await new Promise(r => setTimeout(r, 1000));
  return ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => c.componentType === 'part');
};
const before21 = await canvasParts('87d3349289e30d13');
const before22 = await canvasParts('8176075c0e165cd6');
out.p21Mismatches = [];
const actual21 = {};
for (const c of before21) actual21[c.designator] = (c.otherProperty || {}).Value || c.name;
for (const [d, v] of Object.entries(expected21)) if (actual21[d] !== v) out.p21Mismatches.push({ designator: d, expected: v, actual: actual21[d] });
for (const d of Object.keys(actual21)) if (!(d in expected21)) out.p21Mismatches.push({ designator: d, expected: 'absent', actual: actual21[d] });
if (out.p21Mismatches.length) return out;
const occupied = new Set([...before21, ...before22].map(c => c.designator));
out.targetConflicts = Object.values(mapping).filter(d => occupied.has(d));
if (out.targetConflicts.length) return out;
out.changes = [];
for (const [oldDes, newDes] of Object.entries(mapping)) {
  try {
    const c = await eda.sch_SourcePrimitiveComponent.get({ ...id22, designator: oldDes });
    if (!c || !c.ok) { out.changes.push({ oldDes, newDes, error: c && c.error }); continue; }
    const r = await eda.sch_PrimitiveComponent.modify(c.value.primitiveId, { designator: newDes });
    out.changes.push({ oldDes, newDes, primitiveId: c.value.primitiveId, result: r && { primitiveId: r.primitiveId, designator: r.designator } });
  } catch (e) { out.changes.push({ oldDes, newDes, exception: String(e && e.message || e) }); }
}
await new Promise(r => setTimeout(r, 2000));
try { out.consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (e) { out.consistentError = String(e && e.message || e); }
const after21 = await canvasParts('87d3349289e30d13');
const after22 = await canvasParts('8176075c0e165cd6');
out.after21 = after21.map(c => c.designator).sort((a,b) => a.localeCompare(b, undefined, {numeric:true}));
out.after22 = after22.map(c => ({ designator: c.designator, value: (c.otherProperty || {}).Value || c.name, primitiveId: c.primitiveId })).sort((a,b) => a.designator.localeCompare(b.designator, undefined, {numeric:true}));
try { out.erc = await eda.sch_Drc.check(false, false, true); } catch (e) { out.ercError = String(e && e.message || e); }
try { out.save = await eda.sch_Document.save(); } catch (e) { out.saveError = String(e && e.message || e); }
return out;
