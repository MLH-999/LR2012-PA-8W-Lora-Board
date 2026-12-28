"""Offline checks using only generated fixtures."""
import sys,unittest,copy
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from test_feedback import sample
from core import digest,load
import rescue
import nudge

class BankFacing(unittest.TestCase):
    def setUp(self):
        b=self.b=sample()
        b['parts']={'U1':b['parts']['J1']}
        b['plane']='GND';b['fixed']={'U1':[14,10,0]}
        self.p={'C1':[9,10,0],'C2':[9,7.5,0]}
        b['rotateRefs']=['C1','C2'];b['lockedRefs']=['U1']
        b['quality']=dict(near=[['U1.1','C1.1',6]],rows=[['Y','C1','C2']])
        b['nativeAngles']=dict(U1=0,C1=0,C2=0)
        for k in self.p:
            b['parts'][k]=dict(body=[1.6,.8],lcsc='C1',pads={
                '1':dict(net='A',th=False,rect=[-.6,0,.7,.7]),
                '2':dict(net='GND',th=False,rect=[.6,0,.7,.7])})
    def test_closer_bank_only(self):
        with patch('nudge.preflight'),patch('nudge.legend'):
            q,turned=nudge.face_anchor(self.b,self.p,set(self.p))
            self.assertEqual(turned,['C1','C2'])
            self.assertEqual(q,{'C1':[9,10,180],'C2':[9,7.5,180]})
            self.assertEqual(nudge.face_anchor(self.b,q,set(q)),(q,[]))
            self.assertEqual(self.p['C1'],[9,10,0])
    def test_full_authorization_and_legend(self):
        with patch('nudge.preflight'),patch('nudge.legend',side_effect=ValueError('NO_ROOM')):
            self.assertEqual(nudge.face_anchor(self.b,self.p,set(self.p)),(self.p,[]))
        with patch('nudge.preflight',side_effect=AssertionError):
            self.assertEqual(nudge.face_anchor(self.b,self.p,{'C1'}),(self.p,[]))
            self.b['legend']['positions']={'C2':[2,2]}
            self.assertEqual(nudge.face_anchor(self.b,self.p,set(self.p)),(self.p,[]))
            self.b['legend']['positions']={}
            self.b['rotateRefs']=['C1']
            self.assertEqual(nudge.face_anchor(self.b,self.p,set(self.p)),(self.p,[]))

class Repair(unittest.TestCase):
    def setUp(self):
        self.b=sample()
        self.ans=dict(candidates=self.b['candidates'])
        self.scope={'X1','X2'}
    def test_never_split_bank(self):
        self.assertEqual(rescue.blocks(self.b,self.scope),[self.scope])
        with self.assertRaisesRegex(ValueError,'NO_ELIGIBLE'):
            rescue.propose(self.b,self.ans,{'X1'})
    def test_bank_orientation_keeps_centers(self):
        p={'C1':[1,3,0],'C2':[1,6,0],'R1':[4,6,90]}
        t={'C1':[4,3,180],'C2':[4,6,180],'R1':[8,2,0]}
        banks=[{'C1','C2'}]
        v=list(rescue.bank_variants(p,t,banks,{'R1'}))
        self.assertEqual(v[0],(p,[]))
        self.assertEqual(v[1],(dict(p,C1=[1,3,180],C2=[1,6,180]),['C1','C2']))
        self.assertEqual(p['C2'],[1,6,0])
        self.assertEqual(list(rescue.bank_variants(p,t,[],set())),[(p,[])])
        self.assertEqual(list(rescue.bank_variants(p,t,banks,{'C1','C2'})),[(p,[])])
    def test_bank_rotation_never_splits_or_duplicates(self):
        p={'C1':[1,3,0],'C2':[1,6,0]}
        for t in (p,dict(p,C1=[4,3,180])):
            self.assertEqual(list(rescue.bank_variants(p,t,[set(p)],set())),[(p,[])])
    def test_explicit_label_blocks_row(self):
        self.b['legend']['positions']={'X2':[2,5]}
        with self.assertRaisesRegex(ValueError,'NO_ELIGIBLE'):
            rescue.propose(self.b,self.ans,self.scope)
    def test_strict_inputs(self):
        for a in ({'candidates':[]},dict(self.ans,rules={}),{'candidates':[{}]},
                  {'candidates':[dict(self.ans['candidates'][0],J1=[3,3,0])] } ):
            with self.assertRaises(ValueError):rescue.inputs(self.b,a,self.scope)
        for bad in (True,45,float('nan')):
            a=copy.deepcopy(self.ans);a['candidates'][0]['X1'][2]=bad
            with self.assertRaisesRegex(ValueError,'SEED_POSE'):rescue.inputs(self.b,a,self.scope)
        for scope in (set(),{'J1'},{'NO_REF'}):
            with self.assertRaisesRegex(ValueError,'SCOPE'):rescue.inputs(self.b,self.ans,scope)
    def test_budget_cannot_change(self):
        p=copy.deepcopy(self.b);p['body']={k:v['body'] for k,v in self.b['parts'].items()}
        rescue.check_policy(self.b,p)
        p['rules']['gap']-=.01
        with self.assertRaisesRegex(ValueError,'POLICY_CHANGED'):rescue.check_policy(self.b,p)
    def test_no_second_stage_when_original_passed(self):
        with TemporaryDirectory() as d,patch('rescue.evaluate',return_value=({'winner':[0,0]},[])),patch('rescue.propose',side_effect=AssertionError):
            rep=rescue.run(self.b,self.ans,self.scope,Path(d))
            self.assertEqual(rep['selected'],'raw')
            self.assertEqual(load(Path(d)/'selected.json'),self.ans)
            self.assertEqual(rep['release'],'BLOCKED')
    def test_preserve_raw_failure(self):
        with TemporaryDirectory() as d:
            out=Path(d);report=rescue.run(self.b,self.ans,{'X1'},out)
            self.assertIsNone(report['selected'])
            self.assertTrue((out/'raw/trials.json').is_file())
            self.assertFalse((out/'selected.json').exists())
    def test_scope_and_provenance(self):
        b=self.b
        b['parts']['X3']=copy.deepcopy(b['parts']['X1'])
        b['nativeAngles']['X3']=0
        seed=self.ans['candidates'][0]
        seed['X3']=[12,9,0]
        before=digest(b)
        def build(c,count):
            c['rules']['gap']=0
            return [{'X1':[6,8,0],'X2':[6,11,0],'X3':[11,12,0]}],{}
        with patch('rescue.synthesize',build):
            ps,meta=rescue.propose(b,self.ans,self.scope)
        self.assertEqual(len(ps),1)
        self.assertEqual(meta['origins'][0]['kept'],['X3'])
        self.assertEqual(ps[0]['X3'],seed['X3'])
        self.assertEqual(digest(b),before)
        self.assertEqual(meta['origins'][0]['after'],digest(ps[0]))
