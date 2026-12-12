const P5 = "dd91f168753a1550";
await eda.dmt_EditorControl.openDocument(P5);
await eda.dmt_EditorControl.waitForDocumentReady(P5, 30000);
const idP5 = { projectId: "5da3c7180c2b4eb09df36a0045f82e65", schematicName: "SCH_Handheld_Mainboard", pageName: P5 };
const wanted = ["LED4","LED5","LED6","LED7","U8","R53","R54","R55","R56"];
const out = {};
for (const d of wanted) {
  try {
    const q = await eda.sch_SourcePrimitiveComponent.get({ ...idP5, designator: d });
    if (q && q.ok && q.value) {
      const c = q.value;
      out[d] = { x: c.x, y: c.y, pins: (c.pins||[]).map(p=>({n:p.pinNumber,name:p.pinName,x:p.x,y:p.y})) };
    } else out[d] = null;
  } catch(e) { out[d] = "ERR:"+e.message; }
}
const wires = (await eda.sch_PrimitiveWire.getAll()) || [];
out._wires = [];
for (const w of wires) {
  const a = w.line || [];
  let near = false;
  for (let i=0;i<a.length;i+=2) { if (a[i]>=300&&a[i]<=1150&&a[i+1]>=690&&a[i+1]<=830) { near=true; break; } }
  if (near) out._wires.push({ id: w.primitiveId, net: w.net||null, line: a });
}
return JSON.stringify(out);
