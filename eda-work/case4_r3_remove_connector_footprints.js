const pcbUuid = 'd20fcd23e9f4b231';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('PCB未就绪');
const allBefore = await eda.pcb_PrimitiveComponent.getAll();
const targets = allBefore.filter(c => ['J1','J2','J3','J4'].includes(c.getState_Designator()));
if (targets.length !== 4) throw new Error('J1-J4数量不是4，停止删除');
const removed = targets.map(c => ({ id: c.getState_PrimitiveId(), designator: c.getState_Designator(), footprint: c.getState_Footprint()?.name }));
const deleted = await eda.pcb_PrimitiveComponent.delete(targets.map(c => c.getState_PrimitiveId()));
if (!deleted) throw new Error('删除普通连接器封装失败');
const saved = await eda.pcb_Document.save();
if (!saved) throw new Error('删除连接器后保存失败');
await new Promise(r => setTimeout(r, 1200));
const get = (o, n) => typeof o[n] === 'function' ? o[n]() : null;
const components = [];
for (const c of await eda.pcb_PrimitiveComponent.getAll()) {
  const id = c.getState_PrimitiveId();
  const bbox = await eda.pcb_Primitive.getPrimitivesBBox([id]);
  const pins = await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(id);
  components.push({
    id, designator: c.getState_Designator(), footprint: c.getState_Footprint(),
    xMil: c.getState_X(), yMil: c.getState_Y(), rotation: c.getState_Rotation(), bbox,
    pins: pins.map(p => ({
      id: get(p,'getState_PrimitiveId'), number: get(p,'getState_PadNumber'), net: get(p,'getState_Net'),
      xMil: get(p,'getState_X'), yMil: get(p,'getState_Y'), pad: get(p,'getState_Pad'), hole: get(p,'getState_Hole'),
      rotation: get(p,'getState_Rotation'), layer: get(p,'getState_Layer')
    }))
  });
}
const pads = await eda.pcb_PrimitivePad.getAll();
const drcPassed = await eda.pcb_Drc.check(true, false, false);
return { removed, deleted, saved, componentCount: components.length, manualHalfHoleCount: pads.length, components, drcPassed };
