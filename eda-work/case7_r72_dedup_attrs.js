// R72: 删除5页堆叠重复属性/标签（同值同坐标，保留一份）
const pages = {
  P1_CHARGER: '1643c4caa4ecc645',
  P2_POWER: 'c6d0621ca8032a81',
  P3_MODPOWER: '855a05dd6ee8baa9',
  P4_MCU_HMI: 'c55c15acd9947f77',
  P5_MODULES: 'dd91f168753a1550'
};
const result = {};
for (const [name, uuid] of Object.entries(pages)) {
  const tab = await eda.dmt_EditorControl.openDocument(uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || uuid, 30000);
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await new Promise(r => setTimeout(r, 500));
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const groups = new Map();
  for (const a of attrs) {
    let v = '';
    try { v = a.getState_Value() || ''; } catch (e) {}
    if (!v) continue;
    const key = JSON.stringify([v, Math.round(a.getState_X()), Math.round(a.getState_Y())]);
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(a.getState_PrimitiveId());
  }
  const toDelete = [];
  for (const ids of groups.values()) { ids.sort(); for (let i = 1; i < ids.length; i++) toDelete.push(ids[i]); }
  let deleted = 0;
  if (toDelete.length) {
    const del = await eda.sch_PrimitiveObject.delete(toDelete);
    if (!del) throw new Error(name + ' 属性删除返回false: ' + toDelete.length);
    deleted = toDelete.length;
    await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
    await new Promise(r => setTimeout(r, 500));
  }
  result[name] = { before: attrs.length, deleted, after: ((await eda.sch_PrimitiveAttribute.getAll()) || []).length };
}
return result;
