const pcbUuid = 'd20fcd23e9f4b231';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('PCB未就绪');
const before = await eda.pcb_PrimitiveString.getAll();
if (before.length) throw new Error('已有丝印文字，禁止重复放置半孔标签');
const mm = v => v / 0.0254;
const bottom = [
  [6, 'GND'], [8, 'P3V3'], [10, 'BUSY'], [12, 'NSS'], [14, 'SCK'], [16, 'MOSI'], [18, 'MISO'], [20, 'NRESET'],
  [22, 'GND'], [24, '3V6'], [26, '7V2'], [28, 'DIO5'], [30, 'DIO6'], [32, 'DIO7'], [34, 'DIO8'], [36, 'GND']
];
const top = [[6, 'GND'], [8, 'GND'], [34, 'ANT'], [36, 'GND']];
const requested = [];
for (const [x, text] of bottom) requested.push({ xMm: x, yMm: 1.1, text });
for (const [x, text] of top) requested.push({ xMm: x, yMm: 30.9, text });
const ids = [];
for (const t of requested) {
  const s = await eda.pcb_PrimitiveString.create(3, mm(t.xMm), mm(t.yMm), t.text, 'default', 22, 4, 5, 90, false, 0, false, true);
  ids.push(s.getState_PrimitiveId());
}
const saved = await eda.pcb_Document.save();
if (!saved) throw new Error('半孔丝印保存返回false');
await new Promise(r => setTimeout(r, 1200));
const all = await eda.pcb_PrimitiveString.getAll();
const readback = all.map(s => ({
  id: s.getState_PrimitiveId(), layer: s.getState_Layer(), text: s.getState_Text(),
  xMm: s.getState_X() * 0.0254, yMm: s.getState_Y() * 0.0254,
  fontSizeMil: s.getState_FontSize(), lineWidthMil: s.getState_LineWidth(), rotation: s.getState_Rotation()
}));
const drcPassed = await eda.pcb_Drc.check(true, false, false);
await eda.pcb_Document.zoomToBoardOutline();
return { saved, ids, count: readback.length, readback, drcPassed };
