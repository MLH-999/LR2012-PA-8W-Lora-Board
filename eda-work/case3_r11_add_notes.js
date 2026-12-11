const projectId = 'd68c5dab861e46ecb125114904b982b4';
const pageUuid = '8dffb45725eac925';
const id23 = { projectId, schematicName: 'Schematic1', pageName: 'P23' };
const out = { added: [], errors: [] };
const err = e => { try { return JSON.stringify(e); } catch (_) { return String(e && e.message || e); } };
const check = (r, label) => {
  if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error));
  return r;
};
const notes = [
  {
    x: 90, y: 570,
    text: '二级PA：HTL7G06S009P，7.2V，IDQ≈200mA\n一级PA_OUT≈27dBm，目标PA2_OUT≈39dBm'
  },
  {
    x: 90, y: 525,
    text: '微带等效（只备注长度，不建实体电感）：输入3/5/2/4mm，栅偏2mm\n漏极3+3/5/4mm；7V2_PA→L32为20mm，L32→漏极为4mm'
  },
  {
    x: 680, y: 585,
    text: 'L32：0.8mm漆包线，内径1.5mm，8匝\n打样重新调匹配并测温'
  },
  {
    x: 680, y: 535,
    text: '电源：IDD(max)≈1.852A，馈电按≥4A设计\n走线≥2.5mm或等效铺铜；主板提供7.2V'
  },
  {
    x: 680, y: 485,
    text: '热设计：预计耗散≈5.3W\nSOT-89散热盘接GND，布热过孔及大面积铺铜'
  },
  {
    x: 80, y: 205,
    text: 'SKY13330风险：39dBm对40dBm绝对最大输入仅1dB裕量\nLoRa突发工作；打样限制连续满功率并测温'
  }
];
try {
  const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || pageUuid, 30000);
  await new Promise(r => setTimeout(r, 800));
  for (const note of notes) {
    const r = check(await eda.sch_SourcePrimitiveText.add({ ...id23, ...note, rotation: 0 }), 'add note ' + note.text.slice(0, 20));
    out.added.push({ ...note, result: r });
  }
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await new Promise(r => setTimeout(r, 1200));
  await eda.dmt_EditorControl.openDocument(pageUuid);
  const texts = (await eda.sch_PrimitiveText.getAll()) || [];
  out.readbackTexts = texts.map(t => ({
    primitiveId: typeof t.getState_PrimitiveId === 'function' ? t.getState_PrimitiveId() : t.primitiveId,
    content: typeof t.getState_Content === 'function' ? t.getState_Content() : (t.content || t.text)
  })).filter(t => t.content && (t.content.includes('二级PA') || t.content.includes('微带等效') || t.content.includes('L32：') || t.content.includes('IDD(max)') || t.content.includes('热设计') || t.content.includes('SKY13330风险')));
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r11_add_notes', 'Protel2');
  out.netlist = await file.text();
  out.saved = await eda.sch_Document.save();
  out.persist = check(await eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs: 60000 }), 'persist');
} catch (e) {
  out.fatal = err(e);
  try { await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (_) {}
}
return out;
