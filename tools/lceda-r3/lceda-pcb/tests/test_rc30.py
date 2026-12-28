"""Run with python lceda-pcb/scripts/launch.py test30, offline."""
from pathlib import Path
import tempfile,unittest,sys,json,zipfile,copy
root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root),str(root/'lceda-pcb/scripts')]
from handoff import permit_status,verify
import clean
from lib import design_review,composition,neat,jsgen
from project import extract
from router import compete
from core import load,audit
from finish import budgets,legend,verify_legend
from native import generate,records,serialize
from powercell import cell

class RC30(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ex=root/'lceda-pcb/examples'
        cls.source=ex/'dsjr13-empty.epro2'
        cls.cfg=load(ex/'dsjr13-right.json')
        r,s,f=[load(clean.SAMPLE/(name+'.json')) for name in ('dsjr13-revB','dsjr-inspect','dsjr-frame')]
        cls.p,_=neat.best(composition.expand(r,s,f),r['globalNets'],2,0,r['railGroups'])
        with zipfile.ZipFile(cls.source) as z:cls.raw=z.read('DSJR13-TEST.epru')
        cls.b,cls.template,_=extract(cls.raw,cls.cfg)
        cls.d,cls.trials=compete(cls.b)
    def test_electrical(self):
        p=copy.deepcopy(self.p)
        self.assertEqual(design_review.review(p)['status'],'NO_FINDINGS')
        p['targetNetlist']['C6.1']='VIN'
        self.assertIn('DECOUPLING',[t['rule'] for t in design_review.review(p)['findings']])
        p['parts'][0]['lcsc']='C181517'
        self.assertTrue(design_review.review(p)['blockedIds'])
    def test_silk_and_routing(self):
        self.assertEqual(self.d['choice'],[1,0])
        self.assertEqual(self.trials[0]['reason'],'SILK_PAIR C3 U1')
        self.assertEqual(audit(self.b,self.d)['status'],'PASS')
        self.assertEqual({n for n,l,*rest in self.d['tracks'] if l==2},{'GND'})
        self.assertEqual(len(legend(self.b,self.d)),25)
    def test_budget(self):
        b=copy.deepcopy(self.b)
        b['quality']['neck'][0][-1]=1
        b['quality']['maxLength']['FB']=1
        b['quality']['near'][0][-1]=1
        d=copy.deepcopy(self.d);d['placement']['C4'][1]+=.5
        q=budgets(b,d,audit(self.b,self.d))
        self.assertEqual({e[0] for e in q['errors']},{'NARROW_BUDGET','BANK_ALIGNMENT','TOO_FAR','LENGTH_BUDGET'})
    def test_no_fake_label(self):
        b=copy.deepcopy(self.b);b['legend']['positions']['C1']=self.d['placement']['C1'][:2]
        with self.assertRaisesRegex(ValueError,'SILK_NO_ROOM'):legend(b,self.d)
        r=generate(self.b,self.d,self.template)
        verify_legend(self.b,self.d,r)
        deck=list(records(r));next(v for h,v in deck if h['type']=='STRING')['x']+=10
        with self.assertRaisesRegex(ValueError,'SILK_READBACK'):verify_legend(self.b,self.d,serialize(deck))
    def test_eof(self):
        row=b'{"type":"X"}||{"a":1}'
        self.assertEqual(list(records(row)),list(records(row+b'|\n')))
        with self.assertRaises(ValueError):list(records(row[:-1]))
        with self.assertRaises(ValueError):list(records(row+b'\n'+row))
    def test_empty_page(self):
        self.assertEqual(verify(self.source,self.p)['pins'],39)
        with tempfile.TemporaryDirectory() as td:
            fn=Path(td)/'bad.epro2'
            page=False;deck=[]
            for h,v in records(self.raw):
                if h['type']=='DOCHEAD':page=v['docType']=='SCH_PAGE'
                if not (page and h['type']=='LINE'):deck.append((h,v))
            with zipfile.ZipFile(fn,'w') as z:z.writestr('project2.json','{}');z.writestr('a.epru',serialize(deck))
            with self.assertRaisesRegex(ValueError,'EMPTY_SCHEMATIC_WIRES'):verify(fn,self.p)
    def test_warning_policy(self):
        w=[dict(rule='ATTRMATCHCODE',prims=['J1'])]
        g=dict(warnings=w,drcClassification=dict(warning=w,fatal=[],unknown=[],intermediate_expected=[]),
            selection_blocked=[],electricalUnverified=[],textCollisionWarnings=[],textOverlapWarnings=[],
            checks=[dict(name=k,ok=True) for k in 'netlist_diff_zero drc_zero attrs_name_eq_value_hidden_value_shown geometry_clearance_pass electrical_review_pass'.split()])
        states=['COMPLETE_WITH_WARNINGS']*4
        with self.assertRaises(ValueError):permit_status(g,states)
        self.assertEqual(permit_status(g,states,True),w)
        w[0]['rule']='NETLIST'
        with self.assertRaises(ValueError):permit_status(g,states,True)
    def test_rotation_lock(self):
        raw=list(records(self.template))
        comp=next(v['parentId'] for h,v in raw if h['type']=='ATTR' and v['key']=='Designator' and v['value']=='C1')
        next(v for h,v in raw if h['type']=='COMPONENT' and h['id']==comp)['locked']=True
        import hashlib
        raw=serialize(raw);b=dict(self.b,templateHash=hashlib.sha256(raw).hexdigest())
        with self.assertRaisesRegex(ValueError,'UNSUPPORTED_POSE|LOCKED'):generate(b,self.d,raw)
    def test_header(self):
        js=jsgen.stage_attr(self.p,['J1'])
        self.assertIn('FALLBACK[ref]',js);self.assertIn('2P',js)
    def test_incompatible(self):
        b=copy.deepcopy(self.b);b['parts']['C4']['lcsc']='OTHER'
        with self.assertRaisesRegex(ValueError,'CELL_PART'):cell(b)
if __name__=='__main__':unittest.main(verbosity=2)
