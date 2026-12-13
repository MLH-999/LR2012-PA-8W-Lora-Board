// R70b: 导出5页全部导线/文本/属性坐标，供重叠分析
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
  await new Promise(r => setTimeout(r, 600));
  const wires = ((await eda.sch_PrimitiveWire.getAll()) || []).map(w => {
    let s = null;
    try { s = w.getState_Line(); } catch (e) {}
    let net = null;
    try { net = w.getState_Net(); } catch (e) {}
    return { id: w.getState_PrimitiveId(), line: s, net: net };
  });
  const texts = ((await eda.sch_PrimitiveText.getAll()) || []).map(t => ({
    id: t.getState_PrimitiveId(), x: t.getState_X(), y: t.getState_Y(), str: (t.getState_String || t.getState_Text || (()=>null))()
  }));
  const attrs = ((await eda.sch_PrimitiveAttribute.getAll()) || []).map(t => ({
    id: t.getState_PrimitiveId(), x: t.getState_X(), y: t.getState_Y(), str: (t.getState_String || (()=>null))()
  }));
  out[name] = { wires, texts, attrs };
}
return out;
