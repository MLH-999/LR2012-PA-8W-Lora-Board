// R66b: 4个M2.5安装孔（孔2.7mm，焊盘4.5mm，距边4mm）
const pcbUuid = '5ba8e82ccfbe7d07';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('PCB未就绪');
const before = await eda.pcb_PrimitivePad.getAll();
if (before.length !== 0) throw new Error('已有' + before.length + '个焊盘，非预期初始状态');
const mil = v => v / 0.0254;
const holes = [
  ['MH1', 4, 4], ['MH2', 51, 4], ['MH3', 4, 81], ['MH4', 51, 81]
];
const createdIds = [];
for (const [number, xMm, yMm] of holes) {
  const pad = await eda.pcb_PrimitivePad.create(
    12, number, mil(xMm), mil(yMm), 0,
    ['ELLIPSE', mil(4.5), mil(4.5)], 'GND',
    ['ROUND', mil(2.7)], 0, 0, 0, true, 0, null, null, true
  );
  createdIds.push(pad.getState_PrimitiveId());
}
const saved = await eda.pcb_Document.save();
if (!saved) throw new Error('安装孔保存返回false');
await new Promise(r => setTimeout(r, 1500));
const readback = (await eda.pcb_PrimitivePad.getAll()).map(p => ({
  id: p.getState_PrimitiveId(), number: p.getState_PadNumber(),
  xMm: +(p.getState_X() * 0.0254).toFixed(3), yMm: +(p.getState_Y() * 0.0254).toFixed(3),
  pad: p.getState_Pad(), hole: p.getState_Hole(), net: p.getState_Net()
}));
const drc = await eda.pcb_Drc.check(true, false, true);
return { pcbUuid, createdIds, saved, count: readback.length, readback, drcErrorCount: JSON.stringify(drc).split('"errorType"').length - 1 };
