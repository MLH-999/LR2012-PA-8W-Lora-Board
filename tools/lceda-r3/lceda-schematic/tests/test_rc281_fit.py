"""Offline regression for the dense-symbol fixtures."""
import unittest,sys
from argparse import Namespace
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'canonical'))
import clean
from lib import autoroute,composition,fit_rows as fit,plancheck,offline

class Dense(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d=root/'examples/dense/rt6150b'
        cls.r=clean.read(d/'input.json')
        cls.syms=clean.read(d/'inspect.json')
        cls.frame=clean.read(d.parent/'frame.json')
        cls.base=composition.expand(cls.r,cls.syms,cls.frame)

    def test_frame_and_replay(self):
        self.assertTrue(any(v['object']=='U1' for v in fit.violations(self.base)))
        a=Namespace(tune=True,attempts=1,max_crossings=None)
        p,v=clean.choose_layout(self.base,self.r,a)
        self.assertEqual(v['status'],'OFFLINE_OK')
        self.assertEqual([t['error'] for t in v['trials'][:5]],['LAYOUT_OUTSIDE_FRAME']*5)
        self.assertFalse(fit.violations(p))
        self.assertEqual(p['nc'],self.base['nc'])
        self.assertEqual(offline.simulate(p),(self.base['targetNetlist'],[],[]))
        self.assertTrue(plancheck.validate_plan(p,strict_frame=True)[0])
        q=dict(self.r,**v['fitted'])
        again=composition.expand(q,self.syms,self.frame)
        self.assertEqual(clean.choose_layout(again,q,a)[0],p)

    def test_no_silent_move(self):
        p,v=clean.choose_layout(self.base,self.r,Namespace(tune=False,attempts=1,max_crossings=None))
        self.assertIsNone(p)
        self.assertEqual(len(v['trials']),1)
        self.assertEqual(v['trials'][0]['error'],'LAYOUT_OUTSIDE_FRAME')

    def test_invalid_or_tiny(self):
        with self.assertRaisesRegex(ValueError,'BAD_AXES'):
            composition.arrange(self.base,dict(self.r,axes=[[0,10],[0]]))
        with self.assertRaisesRegex(ValueError,'FIT_CAPACITY'):
            fit.fit(dict(self.base,pageBounds=[0,0,50,50]),self.r)

    def test_obstacle(self):
        q=dict(self.r,rows=[' '.join(self.r['parts'])],pitch=[30,50])
        p=composition.arrange(self.base,q)
        _,v=clean.choose_layout(p,q,Namespace(tune=False,attempts=1,max_crossings=None))
        t=v['trials'][0]
        self.assertEqual((t['error'],t['pin'],t['net']),('ROUTE_NO_PORT','L1.1','LX1'))
        self.assertEqual(t['diagnostics']['counts'],{'BODY':25})
        self.assertEqual(t['diagnostics']['candidates'][0]['source'],'U1')

    def test_reserved(self):
        p=dict(pageBounds=[0,0,200,200],targetNetlist={'U.1':'SW'})
        g=autoroute._Grid(p,5,5,5,set())
        pin=dict(ref='U',pin='1',xy=[80,100],rot=0)
        d=autoroute._port_diagnostics(g,p,pin,[(20,20)],{g.idx(20,20):'VIN'},5,False,set())
        self.assertEqual(d['candidates'][0],dict(xy=(100,100),kind='RESERVED_NET',source='VIN'))

if __name__=='__main__':unittest.main()
