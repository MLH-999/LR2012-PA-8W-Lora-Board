const projectId = 'd68c5dab861e46ecb125114904b982b4';
const system = '0819f05c4eef4c71ace90d822a990e87';
const id23 = { projectId, schematicName: 'Schematic1', pageName: 'P23' };
const out = { added: {}, removed: {}, errors: [] };
const check = (r, label) => { if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error)); return r; };
const open = async uuid => {
  const tab = await eda.dmt_EditorControl.openDocument(uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab || uuid, 30000);
  await new Promise(r => setTimeout(r, 800));
};
try {
  await open('8dffb45725eac925');
  const old = check(await eda.sch_SourcePrimitiveComponent.get({ ...id23, designator: 'C66' }), 'get C66');
  if (!old.value || old.value.x !== 360 || old.value.y !== 300) throw new Error('Unexpected C66 state');
  out.removed.C66 = check(await eda.sch_SourcePrimitiveComponent.remove({ ...id23, primitiveId: old.value.primitiveId }), 'remove C66');
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open('8dffb45725eac925');
  out.added.C66 = check(await eda.sch_SourcePrimitiveComponent.add({
    ...id23, libraryUuid: system, name: 'CL31B475KAHNNNE', x: 360, y: 300,
    designator: 'C66', rotation: 90, mirror: false, properties: { Value: '4.7uF/25V' }
  }), 're-add C66 with verified voltage');
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  await open('8dffb45725eac925');
  const source = check(await eda.sch_SourcePrimitiveComponent.get({ ...id23, designator: 'C66' }), 'read C66');
  out.readback = source.value;
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const valueAttr = attrs.find(a => a.parentPrimitiveId === source.value.primitiveId && a.key === 'Value');
  const nameAttr = attrs.find(a => a.parentPrimitiveId === source.value.primitiveId && a.key === 'Name');
  if (valueAttr) await eda.sch_PrimitiveAttribute.modify(valueAttr.primitiveId, { valueVisible: true, keyVisible: false });
  if (nameAttr) await eda.sch_PrimitiveAttribute.modify(nameAttr.primitiveId, { valueVisible: false, keyVisible: false });
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  out.erc = await eda.sch_Drc.check(false, false, true);
  const file = await eda.sch_ManufactureData.getNetlistFile('case3_r6b_correct_c66_voltage', 'Protel2');
  out.netlist = await file.text();
  out.saved = await eda.sch_Document.save();
} catch (e) {
  out.fatal = String(e && e.message || e);
}
return out;
