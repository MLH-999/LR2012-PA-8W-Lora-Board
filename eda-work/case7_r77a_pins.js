// R77a: 定位问题引脚坐标 + 其压线导线
const pages = {
  P2_POWER: 'c6d0621ca8032a81',
  P3_MODPOWER: '855a05dd6ee8baa9',
  P4_MCU_HMI: 'c55c15acd9947f77',
  P5_MODULES: 'dd91f168753a1550',
  P1_CHARGER: '1643c4caa4ecc645'
};
const problems = [
  ['C20-2','P2_POWER'],['C21-2','P2_POWER'],['C13-2','P2_POWER'],['C23-2','P2_POWER'],
  ['C24-2','P2_POWER'],['C12-2','P2_POWER'],['C15-2','P2_POWER'],['C16-2','P2_POWER'],
  ['Q11-2','P3_MODPOWER'],['LED3-1','P4_MCU_HMI'],
  ['J3-4','P5_MODULES'],['J10-4','P5_MODULES'],['J4-1','P5_MODULES'],['J4-4','P5_MODULES'],
  ['J11-1','P5_MODULES'],['J11-4','P5_MODULES'],
  ['U6-2','P2_POWER'],['J2-1','P5_MODULES'],['J9-1','P5_MODULES'],['U7-47','P4_MCU_HMI'],
  ['J5-2','P4_MCU_HMI'],['J1-1','P5_MODULES'],['J8-1','P5_MODULES'],['U7-23','P4_MCU_HMI'],
  ['U7-8','P4_MCU_HMI'],['U7-35','P4_MCU_HMI'],['U7-2','P4_MCU_HMI']
];
const out = [];
for (const [pp, pg] of problems) {
  const [des, pin] = pp.split('-');
  const uuid = pages[pg];
  const tab = await eda.dmt_EditorControl.openDocument(uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || uuid, 30000);
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await new Promise(r => setTimeout(r, 400));
  // 找器件引脚坐标
  const comps = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const comp = comps.find(c => c.getState_Designator && c.getState_Designator() === des);
  if (!comp) { out.push({pp, pg, err: 'comp not found'}); continue; }
  let pinInfo = null;
  try {
    const pins = comp.getState_Pins ? comp.getState_Pins() : [];
    pinInfo = (pins || []).find(p => String(p.number) === pin || String(p.name) === pin) || null;
  } catch (e) { out.push({pp, pg, err: 'pins ERR ' + e.message}); continue; }
  if (!pinInfo) { out.push({pp, pg, err: 'pin not found'}); continue; }
  const px = pinInfo.x !== undefined ? pinInfo.x : (pinInfo.cx || pinInfo.X);
  const py = pinInfo.y !== undefined ? pinInfo.y : (pinInfo.cy || pinInfo.Y);
  // 找端点压该点的导线
  const wires = ((await eda.sch_PrimitiveWire.getAll()) || []).map(w => ({ id: w.getState_PrimitiveId(), line: w.getState_Line() || [], net: (() => { try { return w.getState_Net() || ''; } catch(e){ return ''; } })() }));
  const touching = [];
  for (const w of wires) {
    const l = w.line;
    const pts = [];
    for (let i = 0; i + 1 < l.length; i += 2) pts.push([l[i], l[i+1]]);
    for (const [x, y] of pts) {
      if (Math.abs(x - px) <= 3 && Math.abs(y - py) <= 3) { touching.push({ id: w.id, line: l, net: w.net }); break; }
    }
  }
  out.push({ pp, pg, px, py, touching: touching.slice(0, 3) });
}
return out;
