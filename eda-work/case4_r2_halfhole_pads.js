const pcbUuid = 'd20fcd23e9f4b231';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('PCB未就绪');
const before = await eda.pcb_PrimitivePad.getAll();
if (before.length) throw new Error('已有独立焊盘，禁止重复放置半孔');
const mm = v => v / 0.0254;
const H = mm(32);
const bottom = [
  ['J1-1', 6, 'GND'], ['J1-2', 8, 'P3V3'], ['J1-3', 10, 'BUSY'], ['J1-4', 12, 'NSS'],
  ['J1-5', 14, 'SCK'], ['J1-6', 16, 'MOSI'], ['J1-7', 18, 'MISO'], ['J1-8', 20, 'NRESET'],
  ['J2-1', 22, 'GND'], ['J2-2', 24, '3V6'], ['J2-3', 26, '7V2'], ['J2-4', 28, 'DIO5'],
  ['J2-5', 30, 'DIO6'], ['J2-6', 32, 'DIO7'], ['J2-7', 34, 'DIO8'], ['J2-8', 36, 'GND']
];
const top = [
  ['J4-1', 6, 'GND'], ['J4-2', 8, 'GND'],
  ['J3-1', 34, '$21N109'], ['J3-2', 36, 'GND']
];
const expected = [];
for (const [number, xMm, net] of bottom) expected.push({ number, xMm, yMm: 0, net });
for (const [number, xMm, net] of top) expected.push({ number, xMm, yMm: 32, net });
const createdIds = [];
for (const p of expected) {
  const pad = await eda.pcb_PrimitivePad.create(
    12, p.number, mm(p.xMm), mm(p.yMm), 0,
    ['ELLIPSE', mm(1.0), mm(1.0)], p.net,
    ['ROUND', mm(0.65)], 0, 0, 0, true, 0, null, null, true
  );
  createdIds.push(pad.getState_PrimitiveId());
}
const saved = await eda.pcb_Document.save();
if (!saved) throw new Error('半孔保存返回false');
await new Promise(r => setTimeout(r, 1500));
const all = await eda.pcb_PrimitivePad.getAll();
const readback = all.map(p => ({
  id: p.getState_PrimitiveId(), number: p.getState_PadNumber(), layer: p.getState_Layer(),
  xMil: p.getState_X(), yMil: p.getState_Y(), xMm: p.getState_X() * 0.0254, yMm: p.getState_Y() * 0.0254,
  pad: p.getState_Pad(), hole: p.getState_Hole(), net: p.getState_Net(),
  metallization: p.getState_Metallization(), locked: p.getState_PrimitiveLock()
}));
const drc = await eda.pcb_Drc.check(true, false, true);
await eda.pcb_Document.zoomToBoardOutline();
return { pcbUuid, requested: expected, createdIds, saved, count: readback.length, readback, drc };
