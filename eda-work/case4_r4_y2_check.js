const pcbUuid = 'd20fcd23e9f4b231';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('PCB未就绪');
const c = (await eda.pcb_PrimitiveComponent.getAll()).find(c => c.getState_Designator() === 'Y2');
if (!c) throw new Error('Y2不存在');
const id = c.getState_PrimitiveId();
const pins = await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(id);
let direct = null;
try { direct = await c.getAllPins(); } catch (e) { direct = { error: String(e) }; }
return {
  id, footprint: c.getState_Footprint(), x: c.getState_X(), y: c.getState_Y(), rotation: c.getState_Rotation(),
  padsState: c.getState_Pads(), pinCount: pins.length,
  pins: pins.map(p => ({ number: p.getState_PadNumber(), net: p.getState_Net(), x: p.getState_X(), y: p.getState_Y() })),
  direct
};
