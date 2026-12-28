"""Evaluate explicit placements, then optionally replace whole functional groups on converter boards."""
import argparse,math
from collections import Counter
from pathlib import Path
from copy import deepcopy
from core import check,load,save,digest,audit
from finish import legend,budgets
from screen import scan,preflight,required_pairs,regressions
from router import compete
from cluster import synthesize
from grouping import groups,links,stats
from feedback import inspect_placement

def inputs(b,answers,allow):
    check(isinstance(answers,dict) and set(answers)=={'candidates'} and isinstance(answers['candidates'],list) and
          1<=len(answers['candidates'])<=8,'EXPECTED_1_TO_8_EXPLICIT_PLACEMENTS')
    check(not any(b.get(k) for k in ('packing','banks','powerCell','spread')),'EXPLICIT_ONLY')
    check(b.get('legend') and b.get('quality') and not regressions(b,b) and not required_pairs(b),'BASELINE_INCOMPLETE')
    check(set(b.get('lockedRefs',[]))<=set(b['fixed']),'LOCKED_POSE_REQUIRED')
    movable=set(b['parts'])-set(b['fixed'])
    check(allow and allow<=movable,'SCOPE')
    for p in answers['candidates']:
        check(isinstance(p,dict) and set(p)==movable,'SEED_SET')
        for k,v in p.items():
            check(isinstance(v,list) and len(v)==3 and all(type(t) in (float,int) and abs(t)<=1e6 and math.isfinite(t) for t in v)
                  and v[2] in (0,90,180,270),'SEED_POSE '+k)
    return movable

def blocks(b,movable):
    result=[];used=set()
    for g in groups(b):
        keys={k.split('.')[0] for k in g['pins']}
        if keys<=movable and not keys&used:
            result.append(keys);used.update(keys)
    result.extend({k} for k in sorted(movable-used))
    # A declared aligned row must be replaced or retained in its entirety.
    for _,*members in b.get('quality',{}).get('rows',[]):
        keys=set(members)&movable
        hit=[s for s in result if s&keys]
        if hit:result=[s for s in result if not s&keys]+[set.union(*hit)]
    return result

def bank_variants(base,template,banks,changed):
    """Original first, then a single intact bank with different pad orientation."""
    yield base,[]
    for bank in banks:
        if bank&changed:continue
        if len({base[k][2] for k in bank})!=1 or len({template[k][2] for k in bank})!=1:continue
        if all(base[k][2]==template[k][2] for k in bank):continue
        q=dict(base)
        for k in sorted(bank):q[k]=[*base[k][:2],template[k][2]]
        yield q,sorted(bank)

def propose(b,answers,allow,limit=4,trials=(),orient_banks=False):
    movable=inputs(b,answers,allow)
    check(1<=limit<=8,'LIMIT')
    banned=set(b['legend'].get('positions',{}))|set(b.get('lockedRefs',[]))
    units=blocks(b,movable)
    permitted=[s for s in units if s<=allow-banned]
    check(permitted and len(units)<=10,'NO_ELIGIBLE_GROUPS')
    banks=[]
    if orient_banks:
        for group in groups(b):
            bank={pin.split('.')[0] for pin in group['pins']}
            if (group['kind']=='C' and len(bank)>1 and bank in permitted and
                    bank<=set(b.get('rotateRefs',[])) and bank not in banks):
                banks.append(bank)
    # cluster may suggest defaults on its copy. Only positions return to the unchanged input.
    options,_=synthesize(deepcopy(b),4)
    excluded={digest(p) for p in answers['candidates']}
    basic={digest(p) for p in options}
    proposals=[];origin=[];reject=Counter()
    seeds=answers['candidates']
    masks=[set.union(*[s for j,s in enumerate(permitted) if mask&(1<<j)])
           for mask in range(1,1<<len(permitted))]
    # Preserve an entire model group in every candidate. Try local changes before broader repairs.
    masks=sorted((s for s in masks if s!=movable),key=lambda s:(len(s),sorted(s)))
    check(masks,'NO_RETAINED_GROUP')
    # For an overlong rail, try its connected bank, divider and pull-up
    # together. The local bypass may be needed to make space for the divider.
    nets=dict(links(b))
    failed={v['net'] for t in trials for v in t.get('overruns',[]) if v['net']!=b['plane']}
    if any(t.get('overruns') for t in trials):
        for g in groups(b):
            if g['kind']!='C' or len(g['pins'])<2:continue
            rail=g['net']
            attached={k.split('.')[0] for k,n in nets.items() if n==rail and k.startswith('R')}
            if not (attached&movable) or (failed and rail not in failed):continue
            core=attached|{k.split('.')[0] for k in g['pins']}
            for other in groups(b):
                refs={k.split('.')[0] for k in other['pins']}
                if other['kind']=='C' and len(refs)==1:core.update(refs)
            priority=set.union(*[unit for unit in units if unit&core])
            if priority in masks:
                masks.remove(priority)
                masks.insert(0,priority)
                break
    conflicts=[]
    for seed in seeds:
        items=inspect_placement(b,{**b['fixed'],**seed})['conflicts']
        conflicts.append([{k.split('.')[0] for k in hit['items']} for hit in items])
    considered=set()
    tries=0
    for changed in masks:
        for template in options:
            for idx,seed in enumerate(seeds):
                if any(not pair.intersection(changed) for pair in conflicts[idx]):continue
                base={k:(template[k] if k in changed else v) for k,v in seed.items()}
                for q,bank in bank_variants(base,template,banks,changed):
                    if tries>=128 or len(proposals)>=limit:break
                    key=digest(q)
                    if key in considered or key in excluded or key in basic:continue
                    considered.add(key)
                    tries+=1
                    pos={**b['fixed'],**q}
                    try:
                        preflight(b,pos)
                        legend(b,dict(placement=pos,vias=[],tracks=[]))
                    except ValueError as e:
                        reject[str(e).split()[0]]+=1
                        continue
                    actual={k for k in movable if seed[k]!=q[k]}
                    centers={k for k in movable if seed[k][:2]==q[k][:2]}
                    check(actual<=allow-banned and any(s<=centers for s in units),'OUT_OF_SCOPE')
                    proposals.append(q)
                    origin.append(dict(seed=idx,template=digest(template),replacedGroups=[sorted(s) for s in units if s<=changed],
                        moved=sorted(actual),kept=sorted(movable-actual),keptCenters=sorted(centers),reorientedBank=bank,
                        before=digest(seed),after=key))
                if len(proposals)>=limit or tries>=128:break
            if len(proposals)>=limit or tries>=128:break
        if len(proposals)>=limit or tries>=128:break
    return proposals,dict(origins=origin,examined=tries,rejected=dict(reject),baseline=digest(b),allow=sorted(allow),
                          templateCount=len(options),release='BLOCKED')

def evaluate(b,candidates,folder,attempts):
    board=dict(b,candidates=candidates)
    folder.mkdir()
    save(folder/'board.json',board)
    review=scan(board,b)
    save(folder/'screen.json',review)
    check(not review['blockers'],'BASELINE '+str(review['blockers'][:2]))
    route,trials=compete(board,attempts)
    save(folder/'trials.json',trials)
    result=dict(**stats(trials),ready=review['ready'],board=digest(board),winner=None)
    if route:
        m=audit(board,route)
        q=budgets(board,route,m)
        check(m['status']==q['status']=='PASS','AUDIT_OR_BUDGET')
        labels=legend(board,route)
        save(folder/'geometry.json',m)
        save(folder/'quality.json',q)
        save(folder/'legend.json',labels)
        save(folder/'route.json',dict(route,inputHash=digest(board)))
        result.update(winner=route['choice'],length=m['length'],vias=m['vias'])
    return result,trials

def check_policy(b,policy):
    check(policy.get('body')=={k:v['body'] for k,v in b['parts'].items()},'POLICY_BODY')
    for k in ('outline','fixed','rules','order','keepouts','quality','legend','rotateRefs','plane','weights',
              'minPadGap','isolation','packing','banks','spread','powerCell'):
        check(policy.get(k)==b.get(k),'POLICY_CHANGED '+k)

def run(b,answers,allowed,out,attempts=4,limit=4,policy=None,orient_banks=False):
    inputs(b,answers,allowed)
    if policy is not None:check_policy(b,policy)
    check(attempts in (1,2,3,4) and 1<=limit<=8,'LIMIT')
    report=dict(status='BLOCKED',release='BLOCKED',baseline=digest(b),inputHash=digest(answers),
                allowed=sorted(allowed),attempts=attempts,limit=limit,orientBanks=orient_banks,selected=None)
    candidates=answers['candidates']
    raw,trials=evaluate(b,candidates,out/'raw',attempts)
    report['raw']=raw
    save(out/'report.json',report)
    if raw['winner'] is not None:
        report['selected']='raw'
    else:
        try:proposals,plan=propose(b,answers,allowed,limit,trials,orient_banks)
        except ValueError as exc:
            report['reason']=str(exc)[:300]
            save(out/'report.json',report)
            return report
        save(out/'changes.json',plan)
        save(out/'proposals.json',dict(candidates=proposals))
        if proposals:
            adjusted,_=evaluate(b,proposals,out/'assisted',attempts)
            report['assisted']=adjusted
            if adjusted['winner'] is not None:
                report['selected']='assisted'
                report['origin']=plan['origins'][adjusted['winner'][0]]
                candidates=proposals
            else:report['reason']='ASSISTED_ROUTING_FAILED'
        else:report['reason']='NO_ELIGIBLE_REPAIR'
    check(digest(b)==report['baseline'] and digest(answers)==report['inputHash'],'INPUT_CHANGED')
    if report['selected']:
        report['status']='OFFLINE_OK'
        save(out/'selected.json',dict(candidates=candidates))
        if policy is not None:save(out/'policy.json',dict(policy,candidates=candidates))
    save(out/'report.json',report)
    return report

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('board','answers','policy','out'):
        ap.add_argument('--'+k,type=Path,required=k!='policy')
    ap.add_argument('--allow',nargs='+',required=True)
    ap.add_argument('--orient-banks',action='store_true',help='Also try rotating a permitted capacitor bank at its original centers')
    ap.add_argument('--attempts',type=int,choices=[1,2,3,4],default=4)
    ap.add_argument('--limit',type=int,choices=range(1,9),default=4)
    a=ap.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    try:
        report=run(load(a.board),load(a.answers),set(a.allow),a.out,a.attempts,a.limit,load(a.policy) if a.policy else None,a.orient_banks)
    except (ValueError,TypeError,KeyError,IndexError,OSError) as exc:
        report=dict(status='BLOCKED',release='BLOCKED',reason=str(exc)[:300])
        save(a.out/'failure.json',report)
    print(report['status'],report.get('selected'),report.get('reason',''),'release BLOCKED')
    return 0 if report['status']=='OFFLINE_OK' else 2

if __name__=='__main__':raise SystemExit(main())
