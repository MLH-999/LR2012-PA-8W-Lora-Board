const projectId = '5da3c7180c2b4eb09df36a0045f82e65';
const schematicName = 'SCH_Handheld_Mainboard';
const pageName = 'P1_CHARGER';
const project = await eda.dmt_Project.getCurrentProjectInfo();
if (!project || project.uuid !== projectId) throw new Error('Unexpected project');
const tabId = await eda.dmt_EditorControl.openDocument('1643c4caa4ecc645');
await eda.dmt_EditorControl.waitForDocumentReady(tabId, 30000);
const parts = await eda.sch_PrimitiveComponent.getAll();
const wanted = parts.filter(p => ['USB1','R4','R6','R20','R21','U1'].includes(p.designator));
const source = {};
for (const designator of ['USB1','R4','R6','R20','R21','U1']) {
  const r = await eda.sch_SourcePrimitiveComponent.get({projectId,schematicName,pageName,designator});
  source[designator] = r && r.value ? r.value : r;
}
const wires = (await eda.sch_PrimitiveWire.getAll()) || [];
const usbWires = wires.filter(w => (w.line || []).some(p => {
  const x = Array.isArray(p) ? p[0] : p.x;
  const y = Array.isArray(p) ? p[1] : p.y;
  return x >= 950 && x <= 1110 && y >= 180 && y <= 320;
}));
const search = {};
for (const q of ['TYPE-C-31-M-12','C165948','TYPE-C 16P']) {
  search[q] = await eda.lib_Device.search(q, undefined, undefined, undefined, 12, 1);
}
return {parts:wanted,source,usbWires,search};
