const pcbUuid = 'd20fcd23e9f4b231';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId) throw new Error('打开PCB失败');
const ready = await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000);
if (!ready) throw new Error('PCB文档未就绪');
const current = await eda.dmt_Pcb.getCurrentPcbInfo();
const components = await eda.pcb_PrimitiveComponent.getAll();
const lines = await eda.pcb_PrimitiveLine.getAll();
const pads = await eda.pcb_PrimitivePad.getAll();
const vias = await eda.pcb_PrimitiveVia.getAll();
let origin = null;
try { origin = await eda.pcb_Document.getCanvasOrigin(); } catch (e) { origin = { error: String(e) }; }
return { pcbUuid, tabId, ready, current, origin, components, lines, pads, vias };
