const projectId = 'd68c5dab861e46ecb125114904b982b4';
const out = { existing: {}, searches: {} };
const err = e => String(e && e.message || e);
const open = async uuid => {
  const tab = await eda.dmt_EditorControl.openDocument(uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || uuid, 30000);
  await new Promise(r => setTimeout(r, 700));
};
for (const [page, uuid, designators] of [
  ['P21', '87d3349289e30d13', ['L2', 'L3', 'L4', 'L5', 'L6', 'L7']],
  ['P22', '8176075c0e165cd6', ['L20', 'L22', 'L23']]
]) {
  await open(uuid);
  out.existing[page] = {};
  for (const designator of designators) {
    try {
      const r = await eda.sch_SourcePrimitiveComponent.get({ projectId, schematicName: 'Schematic1', pageName: page, designator });
      const v = r && r.value;
      out.existing[page][designator] = v ? {
        primitiveId: v.primitiveId, x: v.x, y: v.y, rotation: v.rotation,
        properties: v.properties, pins: v.pins
      } : r;
    } catch (e) { out.existing[page][designator] = { error: err(e) }; }
  }
}
for (const key of ['空心线圈', 'AIR_COIL', 'COIL-TH', '手绕']) {
  for (const lib of [projectId, undefined]) {
    try {
      const r = await eda.lib_Device.search(key, lib, undefined, undefined, 20, 1);
      const list = r && (r.list || r.items || r.result) || r || [];
      out.searches[key + ':' + (lib ? 'project' : 'system')] = Array.isArray(list) ? list.map(d => ({
        name: d.name, uuid: d.uuid, libraryUuid: d.libraryUuid, symbol: d.symbol,
        footprintName: d.footprintName, footprint: d.footprint
      })) : r;
    } catch (e) { out.searches[key + ':' + (lib ? 'project' : 'system')] = { error: err(e) }; }
  }
}
return out;
