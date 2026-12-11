const projectId = 'd68c5dab861e46ecb125114904b982b4';
const pageUuid = '87d3349289e30d13';
const id21 = { projectId, schematicName: 'Schematic1', pageName: 'P21' };
const out = {};
const check = (r, label) => { if (r && r.ok === false) throw new Error(label + ': ' + JSON.stringify(r.error)); return r; };
try {
  out.tab = await eda.dmt_EditorControl.openDocument(pageUuid);
  out.ready = await eda.dmt_EditorControl.waitForDocumentReady(out.tab || pageUuid, 30000);
  await new Promise(r => setTimeout(r, 1000));
  const u3 = check(await eda.sch_SourcePrimitiveComponent.get({ ...id21, designator: 'U3' }), 'get U3').value;
  const ep = u3.pins.find(p => p.pinNumber === '33' && p.pinName === 'GND(EP)');
  out.u3 = { primitiveId: u3.primitiveId, x: u3.x, y: u3.y, rotation: u3.rotation, pinCount: u3.pins.length, pin0Count: u3.pins.filter(p => p.pinNumber === '0').length, ep, properties: u3.properties };
  out.checks = {
    ep33: !!ep,
    noPin0: out.u3.pin0Count === 0,
    pinCount33: u3.pins.length === 33,
    placementOriginal: u3.x === 330 && u3.y === 330 && u3.rotation === 0,
    epCoordinateOriginal: !!ep && ep.x === 380 && ep.y === 225,
    deviceLinked: u3.properties.Device === '17e42b80b998f976',
    symbolLinked: u3.properties.Symbol === 'ae905844c11b7a50',
    footprintLinked: u3.properties.Footprint === '27e3a224243496fd'
  };
  if (Object.values(out.checks).some(v => !v)) throw new Error('U3 EP33 verification failed');
  await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  out.erc = await eda.sch_Drc.check(false, false, true);
  const netfile = await eda.sch_ManufactureData.getNetlistFile('case3_r21_u3_ep33', 'Protel2');
  out.netlist = await netfile.text();
  out.saved = await eda.sch_Document.save();
  out.persist = check(await eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs: 60000 }), 'persist');
  out.pass = true;
} catch (e) {
  out.fatal = String(e && (e.stack || e.message) || e);
  out.pass = false;
}
return out;
