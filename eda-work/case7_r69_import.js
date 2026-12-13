// R69: 原理图已恢复，执行 importChanges 同步153器件进 PCB3
const pcbUuid = '5ba8e82ccfbe7d07';
const schematicUuid = 'c59b414f8abbd8a4';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('PCB未就绪');
await eda.dmt_EditorControl.activateDocument(tabId);
const padsBefore = (await eda.pcb_PrimitivePad.getAll()).length;
const compsBefore = (await eda.pcb_PrimitiveComponent.getAll()).length;
if (compsBefore) throw new Error('PCB已有' + compsBefore + '个器件，禁止重复导入');
const imported = await eda.pcb_Document.importChanges(schematicUuid, true);
if (!imported) throw new Error('importChanges返回false');
await new Promise(r => setTimeout(r, 3000));
const components = (await eda.pcb_PrimitiveComponent.getAll()) || [];
const readback = components.map(c => ({
  designator: c.getState_Designator(), name: c.getState_Name(),
  xMm: +((c.getState_X() || 0) * 0.0254).toFixed(2), yMm: +((c.getState_Y() || 0) * 0.0254).toFixed(2),
  layer: c.getState_Layer(), rotation: c.getState_Rotation(),
  fp: c.getState_Footprint() && c.getState_Footprint().name
}));
const saved = await eda.pcb_Document.save();
const padsAfter = (await eda.pcb_PrimitivePad.getAll()).length;
return { imported, saved, compsBefore, compsAfter: components.length, padsBefore, padsAfter, sample: readback.slice(0, 8) };
