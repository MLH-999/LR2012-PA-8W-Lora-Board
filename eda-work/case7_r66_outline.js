// R66: 主板PCB板框 55x85mm + 探测PCB截图API
const pcbUuid = '5ba8e82ccfbe7d07';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('PCB未就绪');
const before = await eda.pcb_PrimitivePolyline.getAll();
const oldComponents = await eda.pcb_PrimitiveComponent.getAll();
const oldPads = await eda.pcb_PrimitivePad.getAll();
const oldVias = await eda.pcb_PrimitiveVia.getAll();
if (before.length || oldComponents.length || oldPads.length || oldVias.length) throw new Error('PCB已非空，禁止重复创建板框: poly=' + before.length + ' comp=' + oldComponents.length + ' pad=' + oldPads.length + ' via=' + oldVias.length);
const mil = v => v / 0.0254;
const W = mil(55), H = mil(85);
const polygon = eda.pcb_MathPolygon.createPolygon([0, 0, 'L', W, 0, W, H, 0, H, 0, 0]);
const created = await eda.pcb_PrimitivePolyline.create('', 11, polygon, 10, false);
const saved = await eda.pcb_Document.save();
if (!saved) throw new Error('PCB保存返回false');
await new Promise(r => setTimeout(r, 1500));
const all = await eda.pcb_PrimitivePolyline.getAll();
const outlines = all.filter(p => p.getState_Layer() === 11).map(p => ({
  id: p.getState_PrimitiveId(),
  widthMil: p.getState_LineWidth(),
  source: p.getState_Polygon().getSource()
}));
const drc = await eda.pcb_Drc.check(true, false, true);
await eda.pcb_Document.zoomToBoardOutline();
return { pcbUuid, requestedMm: { width: 55, height: 85 }, requestedMil: { width: W, height: H }, createdId: created.getState_PrimitiveId(), saved, outlineCount: outlines.length, outlines, drc };
