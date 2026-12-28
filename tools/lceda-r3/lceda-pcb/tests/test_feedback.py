from pathlib import Path
import sys, unittest, copy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from feedback import brief, inspect_placement
from core import digest
from nudge import repair,run
from project import terminate_snapshot
from native import records,serialize
from screen import scan

def sample():
    def part(n):
        return dict(body=[1.,1.],pads={'1':dict(net=n,th=False,rect=[0,0,.7,.7])},lcsc='C1')
    return dict(parts={'J1':part('A'),'X1':part('A'),'X2':part('B')},
        fixed={'J1':[2.,10.,0]},lockedRefs=['J1'],outline=[0,0,20,20,0],
        schema='route-board/1',layers=2,units='mm',keepouts=[],order=['A','B'],
        rules=dict(gap=.15,edge=.3,minWidth=.2,width=.25,via=.6,drill=.3,
                   annular=.1,bodyGap=.25,step=.1,widths={},noVia=[]),
        nativeAngles={'J1':0,'X1':0,'X2':0},legend={'height':.76,'gap':.18},
        quality=dict(rows=[['Y','X1','X2']]),candidates=[{'X1':[8,9,0],'X2':[8,9.5,0]}])

class Checks(unittest.TestCase):
    def test_delimiters(self):
        payload=serialize([({'type':'BLOB','ticket':2},{'v':'a||b'})])
        for raw in [payload,payload[:-1],payload[:-2],payload[:-2]+b'\n',payload[:-1]+b'\r\n']:
            updated,n=terminate_snapshot(raw)
            self.assertEqual(list(records(updated+payload)),list(records(payload))*2)
            self.assertEqual(terminate_snapshot(updated),(updated,0))
            self.assertEqual(n,0 if raw.endswith(b'|\n') or raw.endswith(b'|\r\n') else (1 if raw.endswith(b'|') else 2))
    def test_invalid_eof(self):
        for raw in (b'{}||{"oops":',b'{}||{"oops":}'):
            with self.assertRaises(ValueError):terminate_snapshot(raw)
    def test_brief_is_seed_independent(self):
        b=sample();r=brief(b)
        self.assertEqual(brief(dict(b,candidates=[],sourcePlanHash='other')),r)
        self.assertEqual(r['parts']['J1']['pins']['1'],['A',2.,10.])
        self.assertEqual(r['parts']['X1']['envelope'],[-.5,-.5,.5,.5])
        self.assertNotIn('candidates',r)
    def test_all_relevant_pairs(self):
        b=sample()
        m=scan(b)['placements'][0]
        self.assertEqual(m['status'],'REJECTED')
        self.assertEqual({r['code']for r in m['detail']['conflicts']},{'BODY_GAP','PAD_GAP'})
    def test_bounded_repair(self):
        b=sample();before=digest(b);p=b['candidates'][0]
        out,r=run(b,dict(candidates=[p]),set(p),1,True)
        self.assertTrue(r['count'])
        for c in out['candidates']:
            self.assertEqual(c['X1'][0],c['X2'][0])
            self.assertGreater(c['X2'][1]-c['X1'][1],1.24)
            for k,v in c.items():
                self.assertEqual(v[2],p[k][2])
                self.assertLessEqual(max(abs(v[j]-p[k][j]) for j in range(2)),1.)
        self.assertEqual(digest(b),before)
    def test_no_override(self):
        b=sample();p=b['candidates'][0]
        for allowed in ({'X2'},set(b['parts']),{'J1'}):
            with self.assertRaises(ValueError):repair(b,p,allowed,1,.02,True)
        b['legend']['positions']={'X1':[6,6]}
        with self.assertRaises(ValueError):repair(b,p,set(p),1,.02,True)
    def test_reject_overreach(self):
        b=sample();p=b['candidates'][0]
        for radius in [.1,0,4]:
            with self.assertRaises(ValueError):repair(b,p,set(p),radius,.02,True)
        with self.assertRaises(ValueError):run(b,dict(candidates=[p],rules={}),set(p),1)
