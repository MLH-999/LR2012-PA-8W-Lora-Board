"""Behavioral checks. No editor, SDK, network, secret or account needed."""
import unittest,copy,sys,tempfile,io,contextlib,shutil,subprocess,json
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'canonical'))
import clean,run_eda
from lib import autoroute,composition,neat,plancheck,devicegeom,geometry_engine,offline,jsgen
from fake_eda import FakeEda
from lib.draft_svg import svg


class Draft(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recipe,cls.geo,cls.frame=[clean.read(clean.SAMPLE/(k+'.json')) for k in ('recipe','inspect','frame')]
        cls.base=composition.expand(cls.recipe,cls.geo,cls.frame)
        cls.plan,cls.report=neat.best(cls.base,cls.recipe['globalNets'],3,0,cls.recipe['railGroups'])

    def test_library_directions(self):
        for side,deg in [('top',90),('bottom',270),('left',180),('right',0)]:
            self.assertEqual(devicegeom.normalize_pin_rotation(deg,side)[0],deg)
        self.assertEqual(self.plan['pinRot']['U1.15'],270)
        self.assertEqual(self.plan['pinRot']['C1.1'],90)
        self.assertIsNone(devicegeom.normalize_pin_rotation(90.1)[0])

    def test_coordinate_roundtrip(self):
        for bounds in [[20,20,1150,805],[-120,-90,200,90]]:
            g=autoroute._Grid({'pageBounds':bounds},5,5,5,set())
            for i in (g.i0,g.i1):
                for j in (g.j0,g.j1):
                    self.assertEqual(g.ij(g.idx(i,j)),(i,j))
                    self.assertIn(g.idx(i,j),range(len(g.blocked)))

    def test_readback_gap(self):
        from lib import gate
        check=lambda v:gate._seg_covered((0,0),(1000,0),v)
        self.assertFalse(check([((0,0),(990,0))]))
        self.assertFalse(check([((0,0),(490,0)),((500,0),(1000,0))]))
        self.assertTrue(check([((0,0),(500,0)),((500,0),(1000,0))]))

    def test_fork_and_duplicate(self):
        w=neat.branches([dict(net='N',pts=a) for a in [[0,5,60,5],[30,5,30,15],[20,5,10,5]]])
        self.assertEqual(neat.junctions(w),[(30,5)])
        self.assertEqual(len(w),3)
        self.assertEqual(list(neat.groups(w)),[[0,1,2]])

    def test_x_crossing(self):
        w=neat.branches([dict(net='A',pts=[0,5,60,5]),dict(net='B',pts=[10,0,10,30])])
        self.assertEqual(neat.junctions(w),[])
        self.assertEqual(len(list(neat.groups(w))),2)
        test=dict(wires=w,pins={},parts=[],bodies={},flags=[],labels=[],pageBounds=[-10,-10,90,90],keepouts=[])
        self.assertEqual(geometry_engine.audit(test)['notices'][0]['xy'],[10,5])

    def test_no_diagonal(self):
        p=copy.deepcopy(self.plan);p['wires'][0]['pts'][0]+=2
        self.assertIn('WIRE_DIAGONAL',[x['code'] for x in plancheck.validate_plan(p)[0]])

    def test_closed_on_audit_failure(self):
        with patch.object(geometry_engine,'audit',side_effect=ValueError('test')):
            self.assertIn('GEOMETRY_ENGINE_FAILED',[x['code'] for x in plancheck.validate_plan(self.plan)[0]])

    def test_bad_inputs(self):
        for field,value in [('lcsc','C0'),('nets',{}),('value','')]:
            r=copy.deepcopy(self.recipe);r['parts']['U1'][field]=value
            with self.assertRaises(ValueError):composition.expand(r,self.geo,self.frame)
        with self.assertRaises(ValueError):clean.unique([('U1',1),('U1',2)])
        with self.assertRaises(ValueError):neat.best(self.base,['GND','VIN'],1,rails=[['U1.1','U1.2']])
        with self.assertRaises(ValueError):neat.best(self.plan)
        with self.assertRaises(ValueError):composition.arrange(self.base,dict(rows=['U1 U1']))

    def test_real_rejects_fixture(self):
        self.assertTrue(plancheck.validate_plan(self.plan,strict_frame=True)[0])
        self.assertEqual(plancheck.validate_plan(self.plan)[0],[])

    def test_result(self):
        self.assertEqual(self.report['metrics']['crossings'],0)
        self.assertEqual(len(self.plan['targetNetlist']),39)
        self.assertEqual(len(set(self.plan['targetNetlist'].values())),7)
        self.assertEqual(offline.simulate(self.plan),(self.base['targetNetlist'],[],[]))
        self.assertEqual(len(self.plan['draft']['parts']),13)
        self.assertEqual(self.report['metrics']['shortSegments'],0)
        self.assertGreater(self.report['metrics']['junctions'],0)
        self.assertTrue(ElementTree.fromstring(svg(self.plan)).tag.endswith('svg'))
        self.assertFalse(self.base['wires'])

    def test_no_stale_text(self):
        p=copy.deepcopy(self.plan);p['draft']['parts']['U1'][0]+=1
        p['meta']['planHash']=plancheck.plan_hash(p)
        self.assertIn('DRAFT_STALE',[x['code'] for x in plancheck.validate_plan(p)[0]])

    def test_deterministic(self):
        p,r=neat.best(self.base,self.recipe['globalNets'],3,0,self.recipe['railGroups'])
        self.assertEqual(p,self.plan)

    def test_spacing_search(self):
        from argparse import Namespace
        p,r=clean.choose_layout(self.base,self.recipe,Namespace(tune=True,attempts=1,max_crossings=None))
        self.assertEqual(len(r['trials']),5)
        self.assertEqual(r['trials'][r['selected']]['cost'],min(t['cost'] for t in r['trials'] if 'cost' in t))
        self.assertEqual(p['targetNetlist'],self.base['targetNetlist'])
        self.assertEqual(offline.simulate(p),(self.base['targetNetlist'],[],[]))
        self.assertEqual(composition.arrange(self.base,dict(self.recipe,pitch=r['pitch']))['pins'],p['pins'])

    def test_dcdc(self):
        folder=root/'examples/dcdc-quality'
        p=clean.read(folder/'input.json');recipe=clean.read(folder/'grid.json')
        original,report=autoroute.autoroute(p)
        before=neat.metrics(original)
        draft,report=neat.best(composition.arrange(p,recipe),recipe['globalNets'],3)
        after=report['metrics']
        print('DCDC',before,after)
        self.assertLess(after['crossings'],before['crossings']/2)
        self.assertLess(after['corners'],before['corners'])
        self.assertEqual(offline.simulate(draft),(p['targetNetlist'],[],[]))
        self.assertEqual(p['blocked'],draft['blocked'])
        self.assertEqual(p['nc'],draft['nc'])
        self.assertEqual(p['layoutIntent'],draft['layoutIntent'])

    def test_main_entry(self):
        fake=FakeEda(copy.deepcopy(self.plan))
        fake.session='mock'; fake.resolve_session=lambda:None
        with tempfile.TemporaryDirectory() as td,contextlib.redirect_stdout(io.StringIO()),patch.object(run_eda,'Eda',return_value=fake) as eda:
            tmp=Path(td);clean.write(tmp/'draft.json',self.plan)
            args=['--plan',str(tmp/'draft.json'),'--cli','fake','--out',str(tmp/'run'),'--new-blank']
            with self.assertRaises(SystemExit) as stop:run_eda.main(args)
            self.assertEqual(stop.exception.code,0)
            summary=clean.read(tmp/'run'/'gate_summary.json')
            self.assertTrue(summary['drawing_pass'])
            self.assertEqual(summary['evidence'],'mock/fake-eda')
            with self.assertRaises(SystemExit) as stop:run_eda.main(args)
            self.assertEqual(stop.exception.code,2)
            self.assertEqual(eda.call_count,1)
            with self.assertRaises(SystemExit) as stop:
                run_eda.main(['--board','both','--cli','fake','--out',str(tmp/'other'),'--new-blank'])
            self.assertEqual(stop.exception.code,2)
            self.assertEqual(eda.call_count,1)

    def test_fake_run(self):
        p=copy.deepcopy(self.plan)
        with tempfile.TemporaryDirectory() as td,contextlib.redirect_stdout(io.StringIO()):
            res=run_eda.BoardRun(FakeEda(copy.deepcopy(p)),p['board'],clean.read(root/'canonical/config.json'),td,
                    plan=p,fresh=True,allow_clear=True).run()
        self.assertEqual(res['status'],'PASS',res.get('failedMessage'))

    @unittest.skipUnless(shutil.which('node'),'Node required for generated JS contract')
    def test_editor_js(self):
        p=self.plan
        code=jsgen.stage_atom_write(p,{},[dict(t='w',i=i) for i in range(len(p['wires']))])
        init='const target='+json.dumps(p)+';\n'
        init+=r"""
const assert=require('node:assert/strict');
let writes=[],attrs=[],wires=[];
const eda={
 dmt_Project:{getCurrentProjectInfo:()=>({uuid:target.projectUuid})},
 dmt_Schematic:{getCurrentSchematicPageInfo:()=>({uuid:target.pageUuid,name:target.pageName,parentSchematicUuid:'s'}),getSchematicInfo:()=>({name:target.schematicName})},
 dmt_EditorControl:{getDocumentReadyState:()=>'ready'},
 sch_PrimitiveText:{getAll:()=>[]},sch_PrimitiveComponent:{getAll:()=>[]},sch_PrimitiveWire:{getAll:()=>wires},
 sch_PrimitiveAttribute:{getAll:()=>attrs,modify:(id,val)=>Object.assign(attrs[id],val)},
 sch_SourcePrimitiveWire:{add:x=>{
    let id='w'+writes.length;writes.push(x);
    let line=[];
    for(let path of x.line)for(let i=0;i+3<path.length;i+=2)line.push(...path.slice(i,i+4));
    wires.push({primitiveId:id,net:x.net,line});
    attrs.push({parentPrimitiveId:id,primitiveId:attrs.length,key:'Name',value:x.net});
    return {ok:true,value:{primitiveId:id}};
 }},
 sch_Document:{save:()=>true,waitForAllDocsConsistent:()=>({ok:true})}
};
"""
        script=init+'async function write(){'+code+'}\nasync function blank(){'+jsgen.stage_clear_batch(p)+'}\n'+r"""
(async()=>{
 await blank();
 let a=await write();
 assert.equal(a.fails.length,0);assert.equal(writes.length,target.draft.nets.length);
 assert.equal(wires.reduce((s,v)=>s+v.line.length/4,0),target.wires.reduce((s,w)=>s+w.pts.length/2-1,0));
 assert(attrs.every(a=>a.valueVisible && Number.isFinite(a.x)));
 await assert.rejects(blank(),/PAGE_NOT_EMPTY/);
 let b=await write();assert.equal(b.created.length,0);assert.equal(writes.length,target.draft.nets.length);
})().catch(e=>{console.error(e);process.exitCode=1});
"""
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/'contract.cjs';f.write_text(script,encoding='utf8')
            r=subprocess.run(['node',str(f)],capture_output=True,timeout=20)
            self.assertEqual(r.returncode,0,r.stderr[:450])

if __name__=='__main__':unittest.main(verbosity=2)
