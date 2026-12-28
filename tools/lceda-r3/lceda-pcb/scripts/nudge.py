"""Local placement repair. Keep angles unless explicitly opting in to capacitor-bank reversal."""
import argparse
import math
from pathlib import Path
import numpy as np
from core import check, load, save, digest, copper, bodies
from finish import ink,legend
from screen import preflight, required_pairs, scan
from grouping import groups

def repair(b,seed,allowed,radius,spare,rows_first):
    fixed=b['fixed']
    check(set(seed)==set(b['parts'])-set(fixed),'SEED_SET')
    check(0 < radius <= 3 and allowed and allowed<=set(seed),'SCOPE')
    check(all(isinstance(p,list) and len(p)==3 and all(type(t) in (int,float) and math.isfinite(t) for t in p)
              and p[2] in (0,90,180,270) for p in seed.values()),'SEED_POSE')
    pos={**fixed,**seed}
    pads=copper(b,pos)
    art=ink(b,pos)
    env={k:list(g.bounds) for k,g in bodies(b,pos).items()}
    def extend(k,g):
        a=env[k]
        for i,q in enumerate(g.bounds):a[i]=(min if i<2 else max)(a[i],q)
    for k,g in art.items():extend(k,g)
    for key,(_,_,g) in pads.items():extend(key.split('.')[0],g)
    q=b.get('quality',{})
    rooms=b.get('legend') or {}
    gap=max(rooms.get('gap',.18),b['rules']['gap'],b['rules']['bodyGap'],b.get('minPadGap',0))+spare
    frozen=set(pos)-allowed | set(rooms.get('positions',{})) | set(b.get('lockedRefs',[]))
    groups=[]
    seen=set()
    for axis,*keys in q.get('rows',[]):
        check(len(keys)>1 and axis in ('X','Y') and not seen.intersection(keys) and
              len(set(keys))==len(keys) and set(keys)<=set(pos),'ROW_SCOPE')
        seen.update(keys)
        if frozen.intersection(keys):frozen.update(keys);continue
        groups.append((keys,'XY'.index(axis)))
    groups.extend(([k],None) for k in sorted(allowed-seen-frozen))
    def priority(group):
        keys,axis=group
        w,h=[env[keys[0]][i+2]-env[keys[0]][i] for i in (0,1)]
        near=any(a.split('.')[0] in keys or c.split('.')[0] in keys for a,c,_ in q.get('near',[]))
        return ((axis is not None)!=rows_first,not near,-w*h,keys[0])
    # A bounded grid around each supplied center, no rotations and no placement from scratch.
    step=.1
    grid=np.arange(-int(radius/step+.00001),int(radius/step+.00001)+1)*step
    dx,dy=(v.ravel() for v in np.meshgrid(grid,grid))
    ox,oy,w,h,_=b['outline']
    edge=max(b['rules']['edge'],rooms.get('edge',.4))
    occupied=[env[k] for k in sorted(frozen)]+list(b.get('keepouts',[]))+list(rooms.get('avoid',[]))
    shift={k:(0,0) for k in frozen}
    for keys,axis in sorted(groups,key=priority):
        relative={k:[0.,0.] for k in keys}
        if axis is not None:
            pitch=pos[keys[1]][axis]-pos[keys[0]][axis]
            check(pitch and len({pos[k][2] for k in keys})==1,'INVALID_ROW')
            for j,k in enumerate(keys):
                check(abs(pos[k][1-axis]-pos[keys[0]][1-axis])<=.01 and
                      abs(pos[k][axis]-pos[keys[0]][axis]-pitch*j)<=.01,'INVALID_ROW')
            width=max(env[k][axis+2]-env[k][axis] for k in keys)
            delta=math.copysign(max(0,math.ceil((width+gap)*10)/10-abs(pitch)),pitch)
            for j,k in enumerate(keys):relative[k][axis]=delta*j
        ok=np.ones(dx.shape,dtype=bool)
        cost=np.zeros(dx.shape)
        for k in keys:
            sx,sy=relative[k];x,y=dx+sx,dy+sy
            a,c,r,t=env[k]
            ok&=(abs(x)<=radius+1e-8)&(abs(y)<=radius+1e-8)
            ok&=(a+x>=ox+edge)&(c+y>=oy+edge)&(r+x<=ox+w-edge)&(t+y<=oy+h-edge)
            for A,C,R,T in occupied:
                ok&=(a+x>=R+gap)|(c+y>=T+gap)|(r+x<=A-gap)|(t+y<=C-gap)
            cost+=x*x+y*y
            for u,v,limit in q.get('near',[]):
                for i,j in ((u,v),(v,u)):
                    ref=j.split('.')[0]
                    if i.split('.')[0]!=k or ref not in shift:continue
                    l=pads[i][2].centroid;z=pads[j][2].centroid
                    dist=(l.x+x-z.x-shift[ref][0])**2+(l.y+y-z.y-shift[ref][1])**2
                    ok&=dist<=limit**2
                    cost+=.12*dist
        check(bool(ok.any()),'NO_LOCAL_SPACE '+','.join(keys))
        hit=int(np.argmin(np.where(ok,cost,np.inf)))
        for k in keys:
            u,v=relative[k]
            x,y=float(dx[hit]+u),float(dy[hit]+v)
            shift[k]=(x,y)
            a,c,r,t=env[k];occupied.append([a+x,c+y,r+x,t+y])
    out={}
    for k,(x,y,a) in seed.items():
        u,v=shift[k]
        out[k]=[round(x+u,6) if u else x,round(y+v,6) if v else y,a]
        check(max(abs(out[k][0]-x),abs(out[k][1]-y))<=radius+1e-6,'MOVEMENT_LIMIT')
    preflight(b,{**fixed,**out})
    return out

def make_room(b,p,seed,allowed,radius):
    """Slide a single obstructed row without changing pitch, angles or membership."""
    def verify(q):
        pos={**b['fixed'],**q}
        preflight(b,pos)
        legend(b,dict(placement=pos,tracks=[],vias=[]))
    try:
        verify(p)
        return p
    except ValueError as exc:
        reason=str(exc)
    restricted=set(b.get('lockedRefs',[]))|set(b['legend'].get('positions',{}))
    for axis,*members in b['quality'].get('rows',[]):
        if reason!='SILK_ROW_NO_ROOM '+str(members) or not set(members)<=allowed-restricted:continue
        dim=1-'XY'.index(axis)
        for count in range(1,1+min(20,math.ceil(radius*20))):
            for sign in (-1,1):
                q={k:list(v) for k,v in p.items()}
                for ref in members:q[ref][dim]=round(q[ref][dim]+count*sign*.1,6)
                if any(abs(q[r][dim]-seed[r][dim])>radius+1e-6 for r in members):continue
                try:verify(q)
                except ValueError:continue
                return q
    raise ValueError(reason)

def face_anchor(b,p,allowed):
    """Try reversing one entire bank, never swapping pin numbers or moving centers."""
    blocked=set(b.get('lockedRefs',[]))|set(b['legend'].get('positions',{}))
    eligible=allowed.intersection(b.get('rotateRefs',[]))-blocked
    rows=[set(row[1:]) for row in b['quality'].get('rows',[])]
    ref=lambda pin:pin.split('.')[0]
    pads=copper(b,{**b['fixed'],**p})
    best=0.;answer=p;turned=[]
    for group in groups(b):
        pins=group['pins'];anchor=group['anchor']
        bank={ref(pin) for pin in pins}
        if (group['kind']!='C' or len(bank)<2 or bank not in rows or not bank<=eligible
                or not bank<=p.keys() or ref(anchor) not in b['fixed']
                or any(row&bank and row!=bank for row in rows)
                or len({p[k][2] for k in bank})!=1):continue
        q=dict(p)
        for k in sorted(bank):q[k]=[*p[k][:2],(p[k][2]+180)%360]
        pos={**b['fixed'],**q};turned_pads=copper(b,pos)
        target=pads[anchor][2].centroid
        savings=[target.distance(pads[pin][2].centroid)-target.distance(turned_pads[pin][2].centroid) for pin in pins]
        if min(savings)<=1e-6 or sum(savings)<=best+1e-6:continue
        try:
            preflight(b,pos)
            legend(b,dict(placement=pos,tracks=[],vias=[]))
        except ValueError:continue
        best=sum(savings);answer=q;turned=sorted(bank)
    return answer,turned

def run(b,answers,allowed,radius,labels=False,orient_banks=False):
    check(b.get('legend') and b.get('quality') and not required_pairs(b),'BASELINE_INCOMPLETE')
    check(not any(b.get(k) for k in ('packing','banks','spread','powerCell')),'EXPLICIT_CANDIDATES_ONLY')
    check(set(answers)=={'candidates'} and isinstance(answers['candidates'],list) and
          1<=len(answers['candidates'])<=12,'CANDIDATE_LIST')
    proposals=[];log=[];seen=set()
    for i,seed in enumerate(answers['candidates']):
        check(isinstance(seed,dict),'CANDIDATE_OBJECT')
        for extra,first in ((.02,True),(.02,False),(0,True),(.22,False)):
            item=dict(seed=i,spare=extra,rowsFirst=first);log.append(item)
            try:
                p=repair(b,seed,allowed,radius,extra,first)
                if labels:p=make_room(b,p,seed,allowed,radius)
                if orient_banks:
                    item['beforeTurn']=digest(p)
                    p,item['reorientedBank']=face_anchor(b,p,allowed)
                key=digest(p)
                check(key not in seen,'DUPLICATE')
                seen.add(key)
                item.update(index=len(proposals),moved=sorted(k for k in p if p[k]!=seed[k]))
                proposals.append(p)
            except ValueError as e:item['reason']=str(e)
    return dict(candidates=proposals),dict(attempts=log,baseline=digest(b),inputHash=digest(answers),
              maxAxisMm=radius,allowed=sorted(allowed),checkLabels=labels,count=len(proposals),release='BLOCKED')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('board','answers','out'):ap.add_argument('--'+k,type=Path,required=True)
    ap.add_argument('--allow',nargs='+',required=True)
    ap.add_argument('--radius',type=float,default=1.)
    ap.add_argument('--labels',action='store_true',help='also reserve aligned label space before routing')
    ap.add_argument('--orient-banks',action='store_true',help='try a 180 degree turn of one permitted capacitor bank after local adjustment')
    ap.add_argument('--policy',type=Path,help='copy the matching policy and change only candidates')
    a=ap.parse_args()
    b=load(a.board);answers=load(a.answers)
    if a.policy:
        policy=load(a.policy)
        check(policy.get('body')=={k:v['body'] for k,v in b['parts'].items()},'POLICY_BODY')
        for k in ('outline','fixed','rules','order','keepouts','quality','legend','rotateRefs','plane','weights',
                  'minPadGap','isolation','packing','banks','spread','powerCell'):
            check(policy.get(k)==b.get(k),'POLICY_CHANGED '+k)
    out,report=run(b,answers,set(a.allow),a.radius,a.labels,a.orient_banks)
    if a.orient_banks:report['orientBanks']=True
    a.out.mkdir(parents=True,exist_ok=False)
    save(a.out/'proposals.json',out)
    save(a.out/'changes.json',report)
    status=scan(dict(b,**out),b)
    save(a.out/'screen.json',status)
    if a.policy and status['status']=='READY':save(a.out/'policy.json',dict(policy,**out))
    print(status['status'],status['ready'],'preflight only. Release BLOCKED.')
    return 0 if status['status']=='READY' else 2

if __name__=='__main__':raise SystemExit(main())
