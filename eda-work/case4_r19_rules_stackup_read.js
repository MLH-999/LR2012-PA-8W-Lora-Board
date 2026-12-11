const pcbUuid = 'd20fcd23e9f4b231';
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
if (!tabId || !(await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000))) throw new Error('PCB未就绪');
const out = {};
for (const [key, fn] of [
  ['ruleConfigurationName', () => eda.pcb_Drc.getCurrentRuleConfigurationName()],
  ['ruleConfiguration', () => eda.pcb_Drc.getCurrentRuleConfiguration()],
  ['regionRules', () => eda.pcb_Drc.getRegionRules()],
  ['layers', () => eda.pcb_Layer.getAllLayers()],
  ['stackup', () => eda.pcb_Layer.getStackup()]
]) {
  try { out[key] = await fn(); } catch (e) { out[key] = { error: String(e && (e.stack || e.message) || e) }; }
}
return out;
