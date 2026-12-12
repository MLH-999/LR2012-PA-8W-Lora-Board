// case7 PCB PDF：分块返回 base64 zip
const a = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const off = a.off || 0, len = a.len || 300000;
const key = 'pcbpdf:' + (a.name || 'x');
try { await eda.dmt_EditorControl.openDocument('5ba8e82ccfbe7d07'); } catch (e) {}
try { await eda.dmt_EditorControl.waitForDocumentReady('5ba8e82ccfbe7d07', 30000); } catch (e) {}
await new Promise(r => setTimeout(r, 2000));
if (off === 0 || !globalThis.__K7PDF || globalThis.__K7PDFKEY !== key) {
  const f = await eda.pcb_ManufactureData.getPdfFile(a.name || 'case7', 'merged', { displayAttributesAsMenu: false, showOutlineOnly: false });
  if (!f) return { err: 'no pdf' };
  globalThis.__K7PDF = await new Promise((res, rej) => { const r = new FileReader(); r.onload = () => res(String(r.result).split(',')[1] || ''); r.onerror = rej; r.readAsDataURL(f); });
  globalThis.__K7PDFKEY = key;
}
const b = globalThis.__K7PDF;
return { total: b.length, off, chunk: b.slice(off, off + len) };
