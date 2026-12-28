"""Design review regression tests. Synthetic graphs do not specify a working circuit."""
import contextlib,copy,io,json,sys,subprocess,tempfile,unittest
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'canonical'))
import clean,run_eda
from lib import composition,plancheck
from lib.design_review import review
from fake_eda import FakeEda
d=root/'examples/dense/lm5175'

def sample():
    return composition.expand(clean.read(d/'layout.json'),clean.read(d/'inspect.json'),clean.read(d.parent/'frame.json'))

def rules(p):
    return {x['rule'] for x in review(p)['findings']}

def topology():
    p=sample()
    # Synthetic branches for the rules being tested. Do not render this graph.
    n=p['targetNetlist']
    for i,v in {3:'VIN',4:'GND',5:'GND',6:'RT',7:'SL',13:'OUT',14:'OUT',16:'SENSE'}.items():
        n['U1.'+str(i)]=v
    for ref,a,b in [('R10','RT','GND'),('C10','SL','GND'),('R11','COMP','A'),('C11','A','GND'),('R12','GND','SENSE')]:
        p['parts'].append(dict(ref=ref))
        n[ref+'.1']=a;n[ref+'.2']=b
    for q in ['Q3','Q4']:n[q+'.2'],n[q+'.3']=n[q+'.3'],n[q+'.2']
    return p

class Review(unittest.TestCase):
    def test_missing(self):
        p=sample()
        p['designReview']={'status':'PASS'}
        p['targetNetlist']['U1.9']='some_new_name'
        v=review(p)
        self.assertEqual(v['status'],'BLOCKED')
        for rule,pins in [('FUNCTION_SINGLETON',{3,9,13,14}),('REQUIRED_NC',{4,5,6,7})]:
            self.assertEqual({x['pin'] for x in v['findings'] if x['rule']==rule},{'U1.'+str(i) for i in pins})
        self.assertIn('PWM_SENSE_SHORT',rules(p))
        self.assertIn('BRIDGE_DS_REVIEW',rules(p))
    def test_same_net(self):
        p=topology()
        self.assertEqual(review(p)['status'],'NO_FINDINGS')
        self.assertEqual(review(p)['notes'][0]['rule'],'ISNS_DISABLED')
        p['targetNetlist'].update({'U1.3':'VOUT','U1.16':'GND'})
        self.assertEqual(rules(p),{'SENSE_COLLISION','PWM_SENSE_SHORT'})
    def test_fake_comp_endpoint(self):
        p=topology()
        p['targetNetlist']['C11.1']='OPEN'
        self.assertIn('COMP_RC_REVIEW',rules(p))
    def test_optional_sense(self):
        p=topology()
        p['targetNetlist'].update({'U1.13':'P','U1.14':'M','R13.1':'P','R13.2':'M'})
        p['parts'].append(dict(ref='R13'))
        self.assertFalse(rules(p))
        p['targetNetlist']['R13.2']='X'
        self.assertIn('FUNCTION_SINGLETON',rules(p))
    def test_missing_pin_names(self):
        p=topology();p['pinNames']={}
        self.assertIn('PIN_MAP',rules(p))
    def test_unknown_chip_and_test_point(self):
        p={'parts':[dict(ref='TP1'),dict(ref='U2')],'targetNetlist':{'TP1.1':'COMP','U2.1':'X'},
           'pinNames':{'TP1':{'1':'COMP'},'U2':{'1':'OUT'}}}
        self.assertEqual(review(p)['status'],'NO_PROFILE')
        self.assertEqual(len(plancheck.netname_issues(p)),2)
        p['pinNames']['U2']['1']='COMP'
        self.assertEqual(rules(p),{'FUNCTION_SINGLETON'})
    def test_cli(self):
        r=subprocess.run([sys.executable,str(root/'canonical/clean.py'),'check','--recipe',str(d/'input.json'),
                          '--inspect',str(d/'inspect.json')],capture_output=True)
        self.assertEqual(r.returncode,2)
        self.assertEqual(json.loads(r.stdout)['designReview']['status'],'BLOCKED')
    def test_rollup(self):
        def row(s):return dict(status=s,productStatus=s.replace('PASS','COMPLETE'),drawing_gate_pass=s!='FAIL')
        w=row('PASS_WITH_WARNINGS')
        b=row('PASS_WITH_BLOCKED')
        self.assertEqual(run_eda.aggregate({'w':w})['productStatus'],'COMPLETE_WITH_WARNINGS')
        self.assertEqual(run_eda.aggregate({'w':w,'b':b})['productStatus'],'COMPLETE_WITH_BLOCKED')
        self.assertEqual(run_eda.aggregate({'b':b,'x':row('FAIL')})['status'],'FAIL')
    def test_output_consistency(self):
        from lib import neat
        recipe,symbols,frame=[clean.read(clean.SAMPLE/(k+'.json')) for k in ('recipe','inspect','frame')]
        p,_=neat.best(composition.expand(recipe,symbols,frame),recipe['globalNets'],3,0,recipe['railGroups'])
        p=copy.deepcopy(p)
        # Force a missing pin map on an otherwise valid routed fixture.
        u=next(x for x in p['parts'] if x['ref']=='U1')
        u['lcsc']='C181517'
        p['meta']['planHash']=plancheck.plan_hash(p)
        with tempfile.TemporaryDirectory() as td,contextlib.redirect_stdout(io.StringIO()):
            g=run_eda.BoardRun(FakeEda(copy.deepcopy(p)),p['board'],clean.read(root/'canonical/config.json'),td,
                    plan=p,fresh=True,allow_clear=True).run()
            self.assertEqual(g['status'],'PASS_WITH_BLOCKED',g.get('failedMessage'))
            self.assertFalse(g['acceptance']['ELECTRICAL_REVIEW_PASS'])
            self.assertFalse(next(c for c in g['checks'] if c['name']=='electrical_review_pass')['ok'])
            board=Path(td)/p['board']
            for fn,key in [('gate.json','productStatus'),('result.json','status'),('checkpoint.json','productStatus')]:
                self.assertEqual(clean.read(board/fn)[key],'COMPLETE_WITH_BLOCKED')
if __name__=='__main__':unittest.main(verbosity=2)
