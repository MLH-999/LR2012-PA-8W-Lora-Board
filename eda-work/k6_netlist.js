try { await eda.dmt_EditorControl.openDocument('87d3349289e30d13'); } catch (e) {}
try { await eda.dmt_EditorControl.waitForDocumentReady('87d3349289e30d13', 30000); } catch (e) {}
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
await new Promise(r => setTimeout(r, 2500));
const f = await eda.sch_ManufactureData.getNetlistFile('LR2012_stage1_PA_K31Pro', 'Protel2');
if (!f) throw new Error('getNetlistFile returned no file');
return await f.text();
