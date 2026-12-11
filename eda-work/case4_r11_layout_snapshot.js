const pcbUuid = 'd20fcd23e9f4b231';
const projectId = 'd68c5dab861e46ecb125114904b982b4';
const halfHoleIds = [
  'cc989ff400d2e7ed','567fe9bc974aca74','72f03fde45f10fb5','2cc782999b17901c',
  '3d076c8dd111a722','66fbbbc16425165d','872f094346220e35','5d4705b398030ef3',
  '1c9d7134845e1126','dbc365f00d9470a3','f85ad7cded8e2c72','4c2b526fcfa81b27',
  'c7404b1aaf2141a0','b32dfde8ccc4b26e','2d27f586ab426fff','e14c2c4c6dfdd7c1',
  'b16ab64067b78227','42610a6db020332e','20d7d95e3f3d30da','8c86566262fa350e'
];
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('PCB未就绪');
await new Promise(r => setTimeout(r, 800));
const get = (o, n) => typeof o[n] === 'function' ? o[n]() : undefined;
const components = [];
for (const c of await eda.pcb_PrimitiveComponent.getAll()) {
  const id = c.getState_PrimitiveId();
  const pins = await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(id);
  components.push({
    id,
    designator: c.getState_Designator(),
    footprint: c.getState_Footprint(),
    layer: c.getState_Layer(),
    xMil: c.getState_X(), yMil: c.getState_Y(), rotation: c.getState_Rotation(),
    bbox: await eda.pcb_Primitive.getPrimitivesBBox([id]),
    pins: pins.map(p => ({
      id: get(p,'getState_PrimitiveId'), number: get(p,'getState_PadNumber'), net: get(p,'getState_Net'),
      xMil: get(p,'getState_X'), yMil: get(p,'getState_Y'), pad: get(p,'getState_Pad'),
      hole: get(p,'getState_Hole'), rotation: get(p,'getState_Rotation'), layer: get(p,'getState_Layer')
    }))
  });
}
const padById = new Map((await eda.pcb_PrimitivePad.getAll()).map(p => [p.getState_PrimitiveId(), p]));
const halfHoles = halfHoleIds.map(id => {
  const p = padById.get(id);
  if (!p) return { id, missing: true };
  return {
    id, number: p.getState_PadNumber(), layer: p.getState_Layer(), net: p.getState_Net(),
    xMil: p.getState_X(), yMil: p.getState_Y(), pad: p.getState_Pad(), hole: p.getState_Hole(),
    metallization: p.getState_Metallization(), locked: p.getState_PrimitiveLock()
  };
});
const outlines = (await eda.pcb_PrimitivePolyline.getAll()).filter(p => p.getState_Layer() === 11).map(p => ({
  id: p.getState_PrimitiveId(), layer: p.getState_Layer(), widthMil: p.getState_LineWidth(), source: p.getState_Polygon().getSource()
}));
const refs = components.map(c => c.designator);
const duplicates = [...new Set(refs.filter((r,i) => refs.indexOf(r) !== i))];
const outsideBoard = components.filter(c => {
  const b = c.bbox;
  return !b || b.minX < -0.06 || b.minY < -0.06 || b.maxX > 42/0.0254 + 0.06 || b.maxY > 32/0.0254 + 0.06;
}).map(c => ({ designator: c.designator, bbox: c.bbox }));
return {
  pcbUuid, projectId, tabId,
  componentCount: components.length,
  duplicateDesignators: duplicates,
  missingFootprint: components.filter(c => !c.footprint || !c.footprint.uuid || !c.footprint.name).map(c => c.designator),
  outsideBoard,
  components, halfHoles, outlines,
  independentPadCount: halfHoles.length,
  trackCount: (await eda.pcb_PrimitiveLine.getAll()).filter(p => p.getState_Layer() !== 11).length,
  viaCount: (await eda.pcb_PrimitiveVia.getAll()).length
};
