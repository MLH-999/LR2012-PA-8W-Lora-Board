// 导出主板原理图当前网表（P1页），用于与基线 case6_r19_full.net 对比
const page = '1643c4caa4ecc645'; // P1_CHARGER
const tab = await eda.dmt_EditorControl.openDocument(page);
await eda.dmt_EditorControl.waitForDocumentReady(tab || page, 30000);
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
await new Promise(r => setTimeout(r, 1500));
const f = await eda.sch_ManufactureData.getNetlistFile('case7_r68_net', 'Protel2');
const txt = await f.text();
return { len: txt.length, txt };
