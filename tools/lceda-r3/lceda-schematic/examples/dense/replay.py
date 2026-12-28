"""Reproduce the six offline routes and compare netlists. Use a fresh directory."""
from pathlib import Path
from argparse import ArgumentParser,Namespace
import sys
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base.parents[1]/'canonical'))
import clean
from lib import composition,offline,plancheck

def run(out):
    out.mkdir(parents=True,exist_ok=False)
    frame=clean.read(base/'frame.json')
    failures=[]
    for name,kind,n,tune,limit in [
        ('rt6150b','input',1,True,16),('rt6150b','layout',6,False,7),
        ('lm5175','input',1,True,74),('lm5175','layout',6,False,25),
        ('dual-rebuilt','layout',2,False,10),('single','layout',6,True,2)]:
        d=base/name
        recipe=d/(kind+'.json')
        initial=d/'input.json' if (d/'input.json').exists() else recipe
        p=composition.expand(clean.read(initial),clean.read(d/'inspect.json'),frame)
        folder=out/(name+'-'+kind)
        r=clean.run(Namespace(action='draw',recipe=recipe,frame=base/'frame.json',inspect=d/'inspect.json',
                              out=folder,attempts=n,tune=tune,fit=False,max_crossings=limit))
        design=r['designReview']
        ok=r['status']=='OFFLINE_OK'
        if name=='lm5175':
            ok=ok and design['status']=='BLOCKED' and {x['pin'] for x in design['findings']
                 if x['rule']=='FUNCTION_SINGLETON'}=={'U1.3','U1.9','U1.13','U1.14'}
        if ok:
            result=clean.read(folder/'plan.json')
            ok=(result['targetNetlist']==p['targetNetlist'] and result['nc']==p['nc']
                and offline.simulate(result)==(p['targetNetlist'],[],[])
                and not plancheck.validate_plan(result)[0] and not r['unverified'] and not r['blocked'])
        print(folder.name,'REGRESSION_OK' if ok else 'FAIL','design='+design['status'],r.get('metrics',r.get('errors')),flush=True)
        if not ok:failures.append(folder.name)
    if failures:raise SystemExit('Failed: '+', '.join(failures))

if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    run(parser.parse_args().out)
