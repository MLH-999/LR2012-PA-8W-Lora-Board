"""Offline behavioural checks. Exercise this release without reading any run directory."""
from pathlib import Path
import sys,unittest,zipfile
from copy import deepcopy
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'scripts'))
from cluster import synthesize
from project import EX,extract
from grouping import *
from screen import regressions,preflight
from router import compete
from finish import legend
from unittest.mock import patch
sys.path.insert(0,str(base.parent/'lceda-schematic'/'canonical'))
from localrails import separate
sys.path.insert(0,str(base.parent))
from handoff import pin_baseline
from tempfile import TemporaryDirectory

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with zipfile.ZipFile(EX/'dsjr13-empty.epro2') as z:
            a,_,_=extract(z.read('DSJR13-TEST.epru'),load(EX/'dsjr13-right.json'))
        a.pop('powerCell')
        a['rotateRefs']=list(set(a['parts'])-set(a['fixed']))
        a['legend']={'height':.76,'gap':.18}
        a['quality']=dict(near=[['U1.10','C1.1',3],['U1.4','C3.1',3],['U1.1','C6.1',3],['U1.3','R2.2',3.5]])
        cls.a=a
    def setUp(self):
        self.b=deepcopy(self.a)
    def test_count(self):
        rows=[dict(candidate=i,stage='preflight' if i<32 else 'route',status='PASS' if i>=65 else 'FAIL') for i in range(68)]
        self.assertEqual(stats(rows),dict(records=68,placements=68,preflightRejected=32,routeAttempts=36,routePassed=3))
    def test_freeze(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp);first=path/'source.json';save(first,self.b)
            h=pin_baseline(path/'layout-01',first)
            self.assertEqual(h,pin_baseline(path/'layout-02',first))
            self.b['quality']['near'].pop();save(first,self.b)
            with self.assertRaisesRegex(ValueError,'BASELINE_CHANGED'):pin_baseline(path/'layout-03',first)
    def test_cluster(self):
        c,rep=synthesize(self.b,2)
        self.assertTrue(c,rep)
        self.assertFalse(regressions(self.a,self.b))
        self.assertIn(['U1.3','R1.1',3.5],self.b['quality']['near'])
        self.assertIn(['Y','C3','C4','C5'],self.b['quality']['rows'])
        pos={**self.b['fixed'],**c[0]}
        lab={x['text']:x for x in legend(self.b,dict(placement=pos,vias=[]))}
        self.assertEqual(len({lab[k]['x'] for k in ('C3','C4','C5')}),1)
        pos['R1'][0]+=10
        self.assertIn('CHECK_DIVIDER',{r[0] for r in advice(self.b,copper(self.b,pos))})
    def test_bad_feedback_before_search(self):
        c,_=synthesize(self.b,1)
        c[0]['R2']=[28,-5,0]
        self.b['candidates']=c
        with patch('router.solve',side_effect=AssertionError('route called')):
            winner,tr=compete(self.b,1)
        self.assertIsNone(winner)
        self.assertIn('TOO_FAR',tr[0]['reason'])
    def test_row_removal(self):
        synthesize(self.b,1);old=deepcopy(self.b)
        self.b['quality']['rows'].pop();self.b['rules'].pop('planeTap')
        self.assertEqual({x[0] for x in regressions(old,self.b)},{'ROW_REMOVED','PLANE_TAP_CHANGED'})
    def test_locked_orientation(self):
        self.b['quality']['rows']=[['X','C1','C2']]
        with self.assertRaisesRegex(ValueError,'BANK_AXIS'):synthesize(self.b,1)
    def test_renumber(self):
        self.b['parts']['R90']=self.b['parts'].pop('R1')
        self.assertIn('R90.1',next(q for q in groups(self.b) if q['kind']=='R')['pins'])
    def test_layers(self):
        self.assertEqual(metrics({},dict(tracks=[['GS',2,0,0,3,4,.25],['P',1,0,0,5,0,.25]],vias=[['GS',1,0,.3,.6]])),
                         dict(bottomMm={'GS':5},viasByNet={'GS':1}))
    def test_split(self):
        a=dict(parts=dict(U1={'nets':{'1':'A','2':'FB'}},C1={'nets':{'1':'A'}}),railGroups=[['U1.1','C1.1']],globalNets=['A'])
        x=separate(a,['C1.1'])
        self.assertEqual(x['railGroups'],[['U1.1'],['C1.1']]);self.assertEqual(a['parts'],x['parts'])
        self.assertEqual(len(a['railGroups']),1)
        for pins in [['U1.2'],['C1.1','C1.1'],['C5.2']]:
            with self.assertRaises(ValueError):separate(a,pins)
if __name__=='__main__':unittest.main(verbosity=2)
