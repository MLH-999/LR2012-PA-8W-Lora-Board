// Runs the REAL extension entry against a synthetic page that reproduces the
// four rules, with a mocked `eda` object. Catches both crashes and wrong rules.
import { readFileSync } from 'node:fs'
import vm from 'node:vm'

const EXT = 'C:/Users/Administrator/Documents/deepseek-harness/default-workspace/eda-overlap-ext/js/index.js'
const code = readFileSync(EXT, 'utf8')

// ---------------------------------------------------------------- fixtures
// EDA coordinates (y up). SVG y = -edaY.
const bodies = [
  { ref: 'D1', rect: [0, 0, 20, 20], pins: [[0, 10], [20, 10]] },
  { ref: 'D2', rect: [5, 5, 25, 25], pins: [[5, 15], [25, 15]] },       // overlaps D1
  { ref: 'R1', rect: [100, 0, 110, 30], pins: [[105, 0], [105, 30]] },
]

const wires = [
  // (0,10) is D1's pin -> connected; (-30,10) reaches nothing AND has no net
  // -> the only true stray on this page
  { a: [0, 10], b: [-30, 10], net: '' },
  // both ends on pins -> clean
  { a: [105, 0], b: [105, 30], net: 'OK_NET' },
  // loose end but the wire carries a net name -> naming a net declares it, so
  // this must NOT be reported as stray
  { a: [400, 400], b: [460, 400], net: 'NAMED_NET' },
  // open space over a wire -> TXT-WIRE expected (no symbol nearby)
  { a: [490, 300], b: [560, 300], net: 'OPEN_WIRE' },
  // Both ends sit on R1's pin stubs: pins connect at (105,0)/(105,30) with
  // length 10, so the drawn stubs reach x=95. A wire drawn between the stubs is
  // attached even though neither end is exactly on a connection point.
  { a: [95, 0], b: [95, 30], net: '' },
]
const labelAnchors = []

// text at EDA (2,18) sits inside D1's body [0,0,20,20]
function svg(texts) {
  const body = texts.map(t =>
    `<text c_partid="${t.owner}" x="${t.x}" y="${-t.y}" text-anchor="${t.anchor || 'start'}" ` +
    `transform="rotate(0, ${t.x}, ${-t.y})" style="font-family:'Arial';font-size:${t.fs || 7}px;">` +
    `<tspan>${t.text}</tspan></text>`).join('\n')
  // a drawn wire crossing D1's body [0,0,20,20] horizontally at y=10
  const wire = `<polyline c_partid="wire" points="-10 -10 30 -10"/>`
  return `<svg xmlns="http://www.w3.org/2000/svg"><g c_partid="part">${body}</g>${wire}</svg>`
}

const TEXTS = [
  // value text drawn across D1's symbol  -> TXT-SYM expected
  { text: 'NCD0603R1', x: 2, y: 18, owner: 'part_attr', fs: 7 },
  // pin number inside the symbol -> must NOT be reported
  { text: '1', x: 4, y: 12, owner: 'part_pin', fs: 5 },
  // value text out in open space, sitting on OPEN_WIRE -> TXT-WIRE (currently off)
  { text: 'OPENVALUE', x: 500, y: 300, owner: 'part_attr', fs: 7 },
  // two part texts on top of each other -> TXT-TXT expected
  { text: 'DESIGNATOR1', x: 700, y: 200, owner: 'part_attr', fs: 7 },
  { text: 'DESIGNATOR2', x: 702, y: 200, owner: 'part_attr', fs: 7 },
  // two net names on top of each other -> LBL-LBL expected
  { text: 'NWCOIL1', x: 200, y: 100, owner: 'netflag', fs: 7 },
  { text: 'NWCOIL2', x: 202, y: 100, owner: 'netflag', fs: 7 },
]

function buildEda(texts) {
  const captured = { markers: [], dialogs: [] }
  return {
    captured,
    eda: {
      dmt_Project: {
        getCurrentProjectInfo: async () => ({
          uuid: 'PROJ',
          data: [{ itemType: 'Board', name: 'B', schematic: { name: 'S1', page: [{ name: 'P1', uuid: 'u' }] } }],
        }),
      },
      sch_PrimitiveComponent: {
        getAll: async () => bodies.map(b => ({ componentType: 'part', designator: b.ref, primitiveId: b.ref })),
        // the checker reads pin stubs from here
        getAllPinsByPrimitiveId: async (id) => {
          const b = bodies.find(x => x.ref === id);
          if (!b) return [];
          return b.pins.map((p, i) => ({
            pinNumber: String(i + 1), pinName: 'P' + (i + 1),
            x: p[0], y: p[1], pinLength: 10, rotation: 0,
          }));
        },
      },
      sch_SourcePin: {
        getGeometry: async ({ primitiveId }) => {
          const b = bodies.find(x => x.ref === primitiveId)
          if (!b) return { ok: false };
          // include pinLength/rotation so the pin-stub logic is exercised
          return { ok: true, value: b.pins.map(p => ({
            x: p[0], y: p[1], pinNumber: '1', pinLength: 10, rotation: 0,
            bodyBBox: { minX: b.rect[0], minY: b.rect[1], maxX: b.rect[2], maxY: b.rect[3] },
          })) };
        },
      },
      sch_PrimitiveWire: { getAll: async () => wires.map(w => ({ net: w.net, line: [w.a[0], w.a[1], w.b[0], w.b[1]] })) },
      sch_PrimitiveAttribute: { getAll: async () => labelAnchors.map(p => ({ key: 'Name', value: 'X', x: p[0], y: p[1] })) },
      sch_ManufactureData: {
        getExportDocumentFile: async () => ({ text: async () => svg(texts) }),
      },
      dmt_EditorControl: {
        removeIndicatorMarkers: async () => true,
        generateIndicatorMarkers: async (shapes) => { captured.markers.push(...shapes); return true },
      },
      sys_Dialog: { showInformationMessage: (m) => { captured.dialogs.push(m) } },
    },
  }
}

async function run(texts) {
  const { eda, captured } = buildEda(texts)
  const ctx = vm.createContext({ eda, console, Object, Array, Math, String, JSON })
  vm.runInContext(code, ctx, { filename: 'index.js' })
  const api = vm.runInContext('edaEsbuildExportName', ctx)
  const result = await api.runCheck()
  return { result, captured }
}

let failures = 0
const check = (n, c, d) => { console.log(`  ${c ? 'ok  ' : 'FAIL'} ${n}${d ? '  — ' + d : ''}`); if (!c) failures++ }

console.log('scenario: four rules on a synthetic page')
const { result, captured } = await run(TEXTS)

console.log('  result:', JSON.stringify(result))
check('no throw', result && result.error === undefined)
check('SYM-SYM detected (D1/D2)', result['SYM-SYM'] === 1, `got ${result['SYM-SYM']}`)
check('TXT-SYM detected (value over symbol)', result['TXT-SYM'] === 1, `got ${result['TXT-SYM']}`)
check('LBL-LBL detected (net names overlap)', result['LBL-LBL'] === 1, `got ${result['LBL-LBL']}`)
check('WIRE-DANGLE detected (exactly the one loose end)', result['WIRE-DANGLE'] === 1, `got ${result['WIRE-DANGLE']}`)
check('pin-number text NOT reported', !String(captured.dialogs[0]).includes('"1" 与'), 'pin text leaked into findings')
check('TXT-WIRE disabled by default', result['TXT-WIRE'] === undefined, `got ${result['TXT-WIRE']}`)
check('SYM-WIRE detected (wire through bodies)', result['SYM-WIRE'] >= 1, `got ${result['SYM-WIRE']}`)
check('TXT-TXT detected (two part texts overlap)', result['TXT-TXT'] >= 1, `got ${result['TXT-TXT']}`)
check('markers drawn for all groups', captured.markers.length >= 4, `got ${captured.markers.length}`)

console.log('\n--- dialog ---')
console.log(captured.dialogs[0])

console.log('\nscenario: clean page (no false positives)')
const CLEAN = [{ text: 'OUTSIDE', x: 500, y: 500, owner: 'netflag', fs: 7 }]
{
  const r = await run(CLEAN)
  // D1/D2 still overlap and the dangling wire still exists in this fixture,
  // so only the text rules must be quiet.
  check('no TXT-SYM', !r.result['TXT-SYM'], `got ${r.result['TXT-SYM']}`)
  check('no LBL-LBL', !r.result['LBL-LBL'], `got ${r.result['LBL-LBL']}`)

}

console.log('\n' + (failures === 0 ? 'ALL ASSERTIONS PASSED' : `${failures} ASSERTION(S) FAILED`))
process.exit(failures === 0 ? 0 : 1)













