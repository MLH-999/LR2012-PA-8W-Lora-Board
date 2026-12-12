// R67b: 修复U.FL占位焊盘间距（0.9→2.0mm）
const pcbUuid = '5ba8e82ccfbe7d07';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('PCB未就绪');
const mil = v => v / 0.0254;
const pads = await eda.pcb_PrimitivePad.getAll();
const ufl = pads.filter(p => { const n = p.getState_PadNumber(); return /^J12[123]$/.test(n) || /^J13[123]$/.test(n); });
if (ufl.length !== 6) throw new Error('U.FL占位焊盘数非6: ' + ufl.length);
const del = await eda.pcb_PrimitivePad.delete(ufl.map(p => p.getState_PrimitiveId()));
if (!del) throw new Error('删除旧U.FL焊盘失败');
const sides = [
  { cx: 15, ant: 'ANT_L', pre: 'J12' },
  { cx: 40, ant: 'ANT_R', pre: 'J13' }
];
const ids = [];
for (const s of sides) {
  const specs = [[1, s.cx - 2, 'MCU-GND'], [2, s.cx, s.ant], [3, s.cx + 2, 'MCU-GND']];
  for (const [pin, x, net] of specs) {
    const pad = await eda.pcb_PrimitivePad.create(
      12, s.pre + '-' + pin, mil(x), mil(82.8), 0,
      ['ELLIPSE', mil(1.4), mil(1.4)], net,
      ['ROUND', mil(0.7)], 0, 0, 0, true, 0, null, null, true
    );
    ids.push(pad.getState_PrimitiveId());
  }
}
const saved = await eda.pcb_Document.save();
if (!saved) throw new Error('保存失败');
await new Promise(r => setTimeout(r, 1500));
const drc = await eda.pcb_Drc.check(true, false, true);
const flat = [];
const walk = n => { if (!n) return; if (n.errorType) flat.push(n.errorType + ':' + (n.ruleName || '')); (n.list || []).forEach(walk); };
(drc || []).forEach(walk);
const counts = {};
flat.forEach(f => counts[f] = (counts[f] || 0) + 1);
return { deleted: ufl.length, recreated: ids.length, saved, drcCounts: counts };
