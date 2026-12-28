import sys,unittest,copy,zipfile,tempfile,contextlib,io
from pathlib import Path
from argparse import Namespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from project import extract,EX
from pcb import run
from router import *
from native import *
from inputs import reconcile
from readback import compare

class Contract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b=load(EX/'tps63020.json');cls.d,cls.history=compete(cls.b,1)
        cls.plan=load(EX/'schematic.json');cls.intent=load(EX/'intent.json')

    def test_connect(self):
        r=audit(self.b,self.d)
        self.assertEqual(r['status'],'PASS')
        self.assertEqual(r['pads'],39)
        self.assertTrue(self.d['vias'])
        self.assertEqual(set(v[0] for v in self.d['vias'])&set(self.b['rules']['noVia']),set())
        self.assertEqual(len(self.history),3)
        self.assertEqual(min(v['cost'] for v in self.history if 'cost' in v),self.history[self.d['choice'][0]]['cost'])

    def test_no_cli_is_recorded_and_never_releases(self):
        with tempfile.TemporaryDirectory() as tmp, patch('native.shutil.which',return_value=None):
            d=Path(tmp)
            result=run(Namespace(cmd='demo',case='power',attempts=1,out=d))
            self.assertEqual(result['status'],'OFFLINE_OK')
            self.assertEqual(result['release'],'BLOCKED')
            self.assertEqual(load(d/'state.json')['stages']['cli_format'],
                             dict(status='BLOCKED',reason='CLI_MISSING'))

    def test_open(self):
        d=copy.deepcopy(self.d);d['tracks']=[v for v in d['tracks'] if v[0]!='SW1']
        self.assertIn(['OPEN','SW1'],[v[:2] for v in audit(self.b,d)['errors']])

    def test_short(self):
        d=copy.deepcopy(self.d);d['tracks'].append(['GND',1,-10.8,.25,10.8,.25,.3])
        self.assertIn('SHORT',[v[0] for v in audit(self.b,d)['errors']])

    def test_via_missing(self):
        d=copy.deepcopy(self.d);d['vias']=[]
        self.assertEqual(audit(self.b,d)['status'],'FAIL')

    def test_via_in_pad(self):
        d=copy.deepcopy(self.d);d['vias'].append(['GND',0,0,.32,.62])
        self.assertIn('VIA_PAD',[v[0] for v in audit(self.b,d)['errors']])

    def test_weak_route(self):
        d=copy.deepcopy(self.d);d['tracks'][0][-1]=.01
        with self.assertRaisesRegex(ValueError,'TRACK_RULE'):audit(self.b,d)

    def test_keepout(self):
        b=copy.deepcopy(self.b);b['keepouts']=[[-1,-1,1,1]]
        with self.assertRaisesRegex(ValueError,'KEEPOUT'):audit(b,self.d)

    def test_locked(self):
        d=copy.deepcopy(self.d);d['placement']['J1'][0]+=1
        with self.assertRaisesRegex(ValueError,'FIXED_MOVED'):audit(self.b,d)

    def test_changed_source(self):
        p=copy.deepcopy(self.plan);p['title']='changed'
        with self.assertRaisesRegex(ValueError,'STALE'):reconcile(self.b,p,self.intent)
        p=copy.deepcopy(self.intent);p['parts'][0]['nets']['1']='OTHER'
        with self.assertRaisesRegex(ValueError,'PIN_NET'):reconcile(self.b,self.plan,p)

    def test_native(self):
        tpl=(EX/'blank.epcb2').read_bytes()
        raw=generate(self.b,self.d,tpl)
        self.assertEqual(readback(raw),{k:self.d[k] for k in ['tracks','vias','placement']})
        with self.assertRaisesRegex(ValueError,'TEMPLATE_CHANGED'):generate(self.b,self.d,raw)

    def test_archive(self):
        with zipfile.ZipFile(EX/'empty-tps.epro2') as z:
            b,raw,_=extract(z.read('empty-tps.epru'),load(EX/'project-policy.json'))
        self.assertEqual(reconcile(b,self.plan,self.intent),self.intent['sourcePlanHash'])
        with self.assertRaisesRegex(ValueError,'BOARD_NOT_EMPTY'):
            extract(generate(self.b,self.d,(EX/'blank.epcb2').read_bytes()),load(EX/'project-policy.json'))

    def test_place_from_relations(self):
        with zipfile.ZipFile(EX/'empty-tps.epro2') as z:
            b,raw,_=extract(z.read('empty-tps.epru'),load(EX/'automatic.json'))
        self.assertNotIn('candidates',b)
        d,rec=compete(b,1)
        self.assertEqual(len(rec),3)
        self.assertEqual(audit(b,d)['status'],'PASS')
        self.assertEqual(set(d['placement']),set(b['parts']))
        self.assertEqual(d['placement']['J1'],b['fixed']['J1'])
        self.assertGreater(d['placement']['L1'][1],d['placement']['U1'][1])

    def test_sandbox(self):
        b=load(EX/'tps62933-sandbox.json')
        d,r=compete(b,1)
        self.assertIn('PROCESS_UNCONFIRMED',b['blockers'])
        self.assertIn('UNASSIGNED U1.1',b['blockers'])
        self.assertTrue(any(v['layout'].startswith('spread') and v['status']=='PASS' for v in r))
        self.assertEqual(audit(b,d)['status'],'PASS')

    def test_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            a=Namespace(cmd='audit',run=tmp);path=Path(tmp)
            b=self.b;d=copy.deepcopy(self.d);d['inputHash']=digest(b);d['tracks']=[]
            save(path/'route.json',d);save(path/'board.json',b)
            for f in ['trials.json','preview.svg','geometry.json']:(path/f).write_text('x')
            hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in path.iterdir()}
            save(path/'state.json',dict(status='OFFLINE_OK',inputHash=digest(b),files=hashes,stages=dict(native_source=dict(status='BLOCKED'))))
            self.assertEqual(run(a)['status'],'BLOCKED')
            (path/'route.json').write_text('{}')
            with self.assertRaisesRegex(ValueError,'STALE'):run(a)

    def test_readback(self):
        b,d=self.b,self.d
        pads=copper(b,d['placement'])
        data=dict(parts=[],planes=[['GND',1],['GND',2]],outline=[['R',mil(-13),mil(9),mil(26),mil(18),0,mil(1)]],
                  drc=[],ratState='active',rat=dict(total=0,items=[],hasMore=False),
                  lines=[[n,l,*map(mil,v)] for n,l,*v in d['tracks']],vias=[[n,*map(mil,v)] for n,*v in d['vias']])
        for k,(x,y,a) in d['placement'].items():
            pins=[]
            for key,(n,l,g) in pads.items():
                if key.startswith(k+'.'):pins.append([key.split('.')[1],n,mil(g.centroid.x),mil(g.centroid.y)])
            data['parts'].append(dict(ref=k,footprint=b['parts'][k]['footprint'],layer=1,x=mil(x),y=mil(y),a=a,pins=pins))
        n,l,x,y,u,v,w=data['lines'].pop()
        data['lines']+=[[n,l,x,y,(x+u)/2,(y+v)/2,w],[n,l,(x+u)/2,(y+v)/2,u,v,w]]
        self.assertIn('POUR_FILL_EMPTY',compare(b,d,data)['issues'])
        data['fills']=[['GND',1,2],['GND',2,0]]
        self.assertIn('POUR_FILL_EMPTY',compare(b,d,data)['issues'])
        data['fills'][1][-1]=1
        self.assertIn('POUR_PATH_MISSING_OR_CHANGED',compare(b,d,data)['issues'])
        e=b['rules']['edge']
        data['planePaths']=[['GND',i,['R',mil(-13+e),mil(9-e),mil(26-2*e),mil(18-2*e),0,mil(1-e)]] for i in (1,2)]
        self.assertEqual(compare(b,d,data)['status'],'READBACK_MATCH')
        data['planePaths'][0][2][1]+=50
        self.assertIn('POUR_PATH_MISSING_OR_CHANGED',compare(b,d,data)['issues'])
        data['rat']['hasMore']=True
        self.assertIn('RATLINES',compare(b,d,data)['issues'])
        data['lines'].pop();data['drc']=[{}]
        self.assertIn('DRC',compare(b,d,data)['issues'])
        self.assertEqual(compare(b,d,data)['status'],'BLOCKED')

if __name__=='__main__':unittest.main(verbosity=2)
