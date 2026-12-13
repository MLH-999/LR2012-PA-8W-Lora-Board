// R70c: 导出5页属性（用getState_Value）+ 导线net名
const pages = {
  P1_CHARGER: '1643c4caa4ecc645',
  P2_POWER: 'c6d0621ca8032a81',
  P3_MODPOWER: '855a05dd6ee8baa9',
  P4_MCU_HMI: 'c55c15acd9947f77',
  P5_MODULES: 'dd91f168753a1550'
};
const out = {};
for (const [name, uuid] of Object.entries(pages)) {
  const tab = await eda.dmt_EditorControl.openDocument(uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || uuid, 30000);
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await new Promise(r => setTimeout(r, 500));
  const attrs = ((await eda.sch_PrimitiveAttribute.getAll()) || []).map(a => {
    let v = '';
    try { v = a.getState_Value() || ''; } catch (e) {}
    return { id: a.getState_PrimitiveId(), x: a.getState_X(), y: a.getState_Y(), v };
  });
  const wires = ((await eda.sch_PrimitiveWire.getAll()) || []).map(w => {
    let net = '';
    try { net = w.getState_Net() || ''; } catch (e) {}
    return { id: w.getState_PrimitiveId(), line: w.getState_Line(), net };
  });
  out[name] = { attrs, wires };
}
return out;
