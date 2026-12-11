const a = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const pageId = a.pageId;
const W = a.w || 2400, H = a.h || 1700, off = a.off || 0, len = a.len || 300000;
const key = pageId + ':' + W + 'x' + H + ':' + a.name;
await eda.dmt_EditorControl.openDocument(pageId);
await eda.dmt_EditorControl.waitForDocumentReady(pageId, 30000);
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
await new Promise(r => setTimeout(r, 2500));
if (off === 0 || !globalThis.__K9IMG || globalThis.__K9IMGKEY !== key) {
  const f = await eda.sch_ManufactureData.getPngFile(a.name || 'sch_k9', { width: W, height: H });
  if (!f) return { err: 'no image' };
  globalThis.__K9IMG = await new Promise((res, rej) => { const r = new FileReader(); r.onload = () => res(String(r.result).split(',')[1] || ''); r.onerror = rej; r.readAsDataURL(f); });
  globalThis.__K9IMGKEY = key;
}
const b = globalThis.__K9IMG;
return { total: b.length, off, chunk: b.slice(off, off + len) };
