const pcbUuid = 'd20fcd23e9f4b231';
const schematicUuid = '2102d0b36fd87724';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('PCB未就绪');
await eda.dmt_EditorControl.activateDocument(tabId);
const before = await eda.pcb_PrimitiveComponent.getAll();
if (before.length) throw new Error('PCB已有器件，禁止重复导入');
const imported = await eda.pcb_Document.importChanges(schematicUuid, true);
if (!imported) throw new Error('importChanges返回false');
await new Promise(r => setTimeout(r, 2000));
const components = await eda.pcb_PrimitiveComponent.getAll();
const readback = components.map(c => ({
  id: c.getState_PrimitiveId(), designator: c.getState_Designator(), name: c.getState_Name(),
  layer: c.getState_Layer(), xMil: c.getState_X(), yMil: c.getState_Y(), rotation: c.getState_Rotation(),
  footprint: c.getState_Footprint(), component: c.getState_Component(),
  otherProperty: c.getState_OtherProperty()
}));
const saved = await eda.pcb_Document.save();
if (!saved) throw new Error('导入后保存返回false');
const netlist = await eda.pcb_Net.getNetlist('JLCEDA');
const drcPassed = await eda.pcb_Drc.check(true, false, false);
return { imported, saved, count: readback.length, components: readback, netlist, drcPassed };
