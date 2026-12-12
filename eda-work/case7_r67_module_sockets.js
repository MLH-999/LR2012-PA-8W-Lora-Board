// R67: 左右模块槽焊盘组（PTH 1.4/0.7 @2.0mm 间距）+ U.FL 占位焊盘
const pcbUuid = '5ba8e82ccfbe7d07';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('PCB未就绪');
const mil = v => v / 0.0254;
// 每侧：控制排8 + 电源排8 + ANT组3 + U.FL组3 = 22
const ctrlNets = ['MCU-GND','P3V3',null,'NSS','SPI1_SCK','SPI1_MOSI','SPI1_MISO',null];
// 左翼与右翼网络名
const sides = [
  { cx: 15, tag: 'L', ctrl: ['MCU-GND','P3V3','BUSY_L','NSS_L','SPI1_SCK','SPI1_MOSI','SPI1_MISO','NRESET_L'],
    pwr: ['MCU-GND','MOD_L_3V6','MOD_L_7V2','DIO5_L','DIO6_L','DIO7_L','DIO8_L','MCU-GND'],
    ant: 'ANT_L', nums: {ctrl:'J1', pwr:'J2', ant:'J3', ufl:'J12'} },
  { cx: 40, tag: 'R', ctrl: ['MCU-GND','P3V3','BUSY_R','NSS_R','SPI1_SCK','SPI1_MOSI','SPI1_MISO','NRESET_R'],
    pwr: ['MCU-GND','MOD_R_3V6','MOD_R_7V2','DIO5_R','DIO6_R','DIO7_R','DIO8_R','MCU-GND'],
    ant: 'ANT_R', nums: {ctrl:'J8', pwr:'J9', ant:'J10', ufl:'J13'} }
];
const expected = [];
for (const s of sides) {
  const x0 = s.cx - 7; // 8脚，间距2mm：x0..x0+14
  for (let i = 0; i < 8; i++) expected.push({ num: s.nums.ctrl + '-' + (i+1), xMm: x0 + i*2, yMm: 76, net: s.ctrl[i] });
  for (let i = 0; i < 8; i++) expected.push({ num: s.nums.pwr + '-' + (i+1), xMm: x0 + i*2, yMm: 78, net: s.pwr[i] });
  expected.push({ num: s.nums.ant + '-1', xMm: s.cx - 2, yMm: 80.5, net: s.ant });
  expected.push({ num: s.nums.ant + '-2', xMm: s.cx,     yMm: 80.5, net: 'MCU-GND' });
  expected.push({ num: s.nums.ant + '-3', xMm: s.cx + 2, yMm: 80.5, net: 'MCU-GND' });
  expected.push({ num: s.nums.ufl + '-1', xMm: s.cx - 0.9, yMm: 82.8, net: 'MCU-GND' });
  expected.push({ num: s.nums.ufl + '-2', xMm: s.cx,       yMm: 82.8, net: s.ant });
  expected.push({ num: s.nums.ufl + '-3', xMm: s.cx + 0.9, yMm: 82.8, net: 'MCU-GND' });
}
// 查重：现有焊盘编号
const before = await eda.pcb_PrimitivePad.getAll();
const existNums = new Set(before.map(p => p.getState_PadNumber()));
const dup = expected.filter(e => existNums.has(e.num));
if (dup.length) throw new Error('焊盘编号冲突: ' + dup.map(d=>d.num).join(','));
const createdIds = [];
for (const p of expected) {
  const pad = await eda.pcb_PrimitivePad.create(
    12, p.num, mil(p.xMm), mil(p.yMm), 0,
    ['ELLIPSE', mil(1.4), mil(1.4)], p.net,
    ['ROUND', mil(0.7)], 0, 0, 0, true, 0, null, null, true
  );
  createdIds.push(pad.getState_PrimitiveId());
}
const saved = await eda.pcb_Document.save();
if (!saved) throw new Error('模块槽焊盘保存返回false');
await new Promise(r => setTimeout(r, 1500));
const all = await eda.pcb_PrimitivePad.getAll();
const readback = all.map(p => ({
  num: p.getState_PadNumber(),
  xMm: +(p.getState_X() * 0.0254).toFixed(2), yMm: +(p.getState_Y() * 0.0254).toFixed(2),
  net: p.getState_Net()
}));
const drc = await eda.pcb_Drc.check(true, false, true);
const flat = [];
const walk = n => { if (!n) return; if (n.errorType) flat.push(n.errorType + ':' + (n.ruleName||'')); (n.list||[]).forEach(walk); };
(drc||[]).forEach(walk);
await eda.pcb_Document.zoomToBoardOutline();
return { createdCount: createdIds.length, saved, totalPads: readback.length, readback, drcFlat: flat };
