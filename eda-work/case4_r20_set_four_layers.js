const pcbUuid = 'd20fcd23e9f4b231';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('PCB未就绪');
const before = await eda.pcb_Layer.getStackup();
const beforeCopper = before.layers.filter(l => l.kind === 'copper').length;
if (beforeCopper !== 2 && beforeCopper !== 4) throw new Error('当前铜层数异常：' + beforeCopper);
let setResult = true;
if (beforeCopper === 2) {
  setResult = await eda.pcb_Layer.setTheNumberOfCopperLayers(4);
  if (!setResult) throw new Error('设置四层失败');
}
const saved = await eda.pcb_Document.save();
if (!saved) throw new Error('四层叠层保存失败');
await new Promise(r => setTimeout(r, 1000));
const after = await eda.pcb_Layer.getStackup();
const allLayers = await eda.pcb_Layer.getAllLayers();
return {
  setResult, saved,
  beforeCopper,
  afterCopper: after.layers.filter(l => l.kind === 'copper').length,
  after,
  activeSignalLayers: allLayers.filter(l => l.type === 'SIGNAL' && l.layerStatus === 1),
  pass: after.layers.filter(l => l.kind === 'copper').map(l => l.layerId).join(',') === '1,15,16,2'
};
