// R70a: 全页审计 —— ERC错误坐标 + 旗标/导线清单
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
  await new Promise(r => setTimeout(r, 800));
  const erc = await eda.sch_Drc.check(false, false, true);
  const errs = [];
  const walk = (n, path) => {
    if (!n) return;
    if (n.type === 'error' || (n.primitives && n.type !== 'warn')) {
      errs.push({ type: n.type, rule: n.rule, sheet: n.sheet, primitives: (n.primitives || []).map(p => ({ id: p.primitiveId, name: p.name })) });
    }
    for (const k of ['list', 'children', 'items']) if (Array.isArray(n[k])) n[k].forEach(c => walk(c, path));
  };
  walk(erc, '');
  // 旗标/网络标签
  let flags = [];
  try {
    const fns = Object.keys(eda).filter(k => /NetFlag|NetLabel|PowerFlag/i.test(k));
    for (const fn of fns) {
      const all = await eda[fn].getAll();
      flags.push({ api: fn, count: (all || []).length });
    }
  } catch (e) { flags.push({ err: String(e && e.message || e) }); }
  out[name] = { ercErrCount: errs.length, errs: errs.slice(0, 50), flags };
}
return out;
