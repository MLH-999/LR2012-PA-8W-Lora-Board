const projectId = 'd68c5dab861e46ecb125114904b982b4';
const pageUuid = '8dffb45725eac925';
const id23 = { projectId, schematicName: 'Schematic1', pageName: 'P23' };
const out = { removed: [], added: [], readback: {}, errors: [] };
const err = e => { try { return JSON.stringify(e); } catch (_) { return String(e && e.message || e); } };
const check = (r, label) => {
  if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error));
  return r;
};

// Only wires created by case3 rounds R8/R9 are eligible for removal.
const keep = new Set([
  'cfbdab2435422384', // PA_OUT -> C56
  'f07299163ba97a67', // PA_EN -> R31
  '33a6e9bb69fc4dd7', // 7V2 -> FB4
  '1e1e4eac8c0eba20'  // C62 -> PA2_OUT
]);
const oldWireIds = [
  '17d1e4025b55906a', 'bac64ed90887c855', '01c6550416d1866f', 'bfc57862ad2ad391',
  '319e2a1743b77aeb', '746023a0a21bce54', '91d86dd4e3dc967c', 'a9ed54c8793c57a4',
  '36fa3ebbc6ae784c', '86db21fff5a22271', 'f42df85ef2790689', 'fd869d115c8f224d',
  'f2cb08d589dadd2c', '3465292d1e8d748d', 'd4f9d68072f948b7', 'd808c418a2feca59',
  'd336a33d5021dcde', '541e6cc82faf6703', 'a87273616be67e7d', 'fe2f5ba9ccf11350',
  '71236bc48ef1bfe4', '136a7e203d1fad6a', '3dd2f9561d06352e', '1713b920e84c7d58',
  'd5f9e642ccdea104', '9a228b1dab074937', 'e04004cf9cfa5b50', '551292e3d725c1b3',
  'd1562508f66fc668', '676bf727ad865f05', 'e9b518cf61623b67', '50915e12bc6106b3',
  '8397665a3051e53c', 'db41014c64837020', '779a9978cccce68c', '98f0dd67a01de801',
  '987ce7b6a519f321', 'dc6f6df17b545021'
];
const mergedLines = [
  // PA2_VGG: R31/R32/C66/C67/C68/R30 and its flag.
  [240,320,260,320,300,320,300,310,300,320,360,320,360,315,360,320,410,320,460,320,460,315,460,320,540,320],
  // 7V2_PA: FB4/C63/C64/C65/L32 and its flag.
  [320,650,340,650,400,650,400,640,400,650,460,650,460,640,460,650,520,650,520,635,520,650,580,650],
  // Gate/input match: C56/C57/C58/L30/C69/R30/Q_PA2-G.
  [215,400,300,400,300,390,300,400,380,400,380,390,380,400,460,400,460,390,460,400,510,400,510,385,510,400,540,400,540,360,540,400,545,400],
  // Drain/output match and L32 feed: Q_PA2-D/C70/C59/C60/L31/L32.
  [620,650,640,650,640,300,600,300,600,345,600,300,640,300,640,265,640,300,710,300,710,290,710,300,780,300,780,290,780,300,830,300],
  // L31/C61/C62.
  [870,300,910,300,910,290,910,300,965,300]
];

try {
  const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || pageUuid, 30000);
  await new Promise(r => setTimeout(r, 800));

  const live = (await eda.sch_PrimitiveWire.getAll()) || [];
  const liveIds = new Set(live.map(w => w.primitiveId));
  for (const primitiveId of oldWireIds) {
    if (keep.has(primitiveId)) continue;
    if (!liveIds.has(primitiveId)) {
      out.removed.push({ primitiveId, skipped: 'not present' });
      continue;
    }
    const r = check(await eda.sch_SourcePrimitiveWire.remove({ ...id23, primitiveId }), 'remove ' + primitiveId);
    out.removed.push({ primitiveId, result: r });
  }
  for (const line of mergedLines) {
    const r = check(await eda.sch_SourcePrimitiveWire.add({ ...id23, line }), 'merge wire ' + line.join(','));
    out.added.push({ line, result: r });
  }

  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await new Promise(r => setTimeout(r, 1500));
  await eda.dmt_EditorControl.openDocument(pageUuid);
  out.readback.wires = ((await eda.sch_PrimitiveWire.getAll()) || []).map(w => ({ primitiveId: w.primitiveId, line: w.line, net: w.net }));
  out.readback.components = ((await eda.sch_PrimitiveComponent.getAll()) || []).filter(c => c.designator || c.componentType === 'netflag').map(c => ({ primitiveId: c.primitiveId, designator: c.designator, net: c.net, x: c.x, y: c.y, rotation: c.rotation }));
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r10_merge_nets', 'Protel2');
  out.netlist = await file.text();
  out.saved = await eda.sch_Document.save();
} catch (e) {
  out.fatal = err(e);
  try { await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); } catch (_) {}
}
return out;
