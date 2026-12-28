"""RC30.1 regression tests. Uses local fixtures only."""
from pathlib import Path
import sys,copy,unittest,zipfile
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from project import EX,extract
from core import *
from router import compete,layouts,Grid
from screen import preflight,regressions,required_pairs,angles,scan
from finish import ink

class Batch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with zipfile.ZipFile(EX/'dsjr13-empty.epro2') as z:
            cls.b,_,_=extract(z.read('DSJR13-TEST.epru'),load(EX/'dsjr13-right.json'))
        cls.pos={**cls.b['fixed'],**list(layouts(cls.b))[1][0]}
    def setUp(self):
        self.c=copy.deepcopy(self.b);self.m=copy.deepcopy(self.pos)
    def test_missing_distance(self):
        self.assertFalse(required_pairs(self.c))
        self.c['quality']['near']=[]
        self.assertEqual(len(required_pairs(self.c)),3)
        self.assertIn('NEAR_REMOVED_OR_LOOSENED',{v[0] for v in regressions(self.b,self.c)})
    def test_weaken(self):
        self.c['quality']['near'][0][-1]+=1
        self.c['quality']['neck'][0][1]*=.5
        self.c['rules']['gap']*=.75
        self.assertEqual({t[0] for t in regressions(self.b,self.c)},{'NEAR_REMOVED_OR_LOOSENED','NECK_LOOSENED','RULE_LOOSENED'})
    def test_art(self):
        self.c['parts']['C2']['topPrinting']=[]
        self.assertIn(['LIBRARY_SILK_CHANGED','C2'],regressions(self.b,self.c))
    def test_fails_before_search(self):
        self.c['quality']['near'][0][-1]=.001
        with patch('router.solve',side_effect=AssertionError('unexpected search')):
            d,tr=compete(self.c)
        self.assertIsNone(d);self.assertTrue(all(t.get('stage')=='preflight' for t in tr))
    def test_all_angles(self):
        self.c['rotateRefs']=[]
        with self.assertRaisesRegex(ValueError,'UNSUPPORTED_POSE.*C1.*C2'):preflight(self.c,self.m)
    def test_flip(self):
        self.m['L1'][2]=180
        x=angles(self.c,self.m,copper(self.c,self.m))['L1']
        self.assertTrue(x['straightCrossing']);self.assertEqual(x['recommended'],0)
    def test_skip_duplicate(self):
        self.c.pop('powerCell');self.c['candidates']=[{k:v for k,v in self.m.items() if k not in self.c['fixed']}]*2
        self.assertEqual(scan(self.c)['placements'][1]['reason'],'DUPLICATE_PLACEMENT')
    def test_mask(self):
        g=Grid(self.c,copper(self.c,self.m));g.protect_ink(self.m);g.mask('GND',.25)
        self.assertGreater(int(g.ink_mask.sum()),0)
        self.assertTrue(g.drills[g.ink_mask].all())
if __name__=='__main__':unittest.main(verbosity=2)
