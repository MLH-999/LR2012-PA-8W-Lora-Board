const pcbUuid = 'd20fcd23e9f4b231';
const projectId = 'd68c5dab861e46ecb125114904b982b4';
const out = {};
try {
  let tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
  if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('保存前PCB未就绪');
  out.saved = await eda.pcb_Document.save();
  if (!out.saved) throw new Error('PCB保存失败');
  await new Promise(r => setTimeout(r, 1800));
  out.closed = await eda.dmt_EditorControl.closeDocument(pcbUuid + '@' + projectId);
  await new Promise(r => setTimeout(r, 1800));
  out.openedProject = await eda.dmt_Project.openProject(projectId);
  out.projectReady = await eda.dmt_Project.waitForReady(projectId, 60000);
  tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
  out.tabId = tabId;
  out.ready = !!(tabId && await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000));
  if (!out.ready) throw new Error('重开后PCB未就绪');
  await new Promise(r => setTimeout(r, 1000));
  out.componentCount = (await eda.pcb_PrimitiveComponent.getAll()).length;
  out.outlineCount = (await eda.pcb_PrimitivePolyline.getAll()).filter(p => p.getState_Layer() === 11).length;
  out.pass = out.saved === true && out.closed === true && out.ready && out.componentCount === 88 && out.outlineCount === 1;
} catch (e) {
  out.fatal = String(e && (e.stack || e.message) || e);
  out.pass = false;
}
return out;
