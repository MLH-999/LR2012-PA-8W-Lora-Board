"""Build small dual-rail converter candidates from this board's pin geometry and constraints."""
from core import *
from grouping import groups,links
from finish import ink,legend
from screen import preflight,regressions,required_pairs
from copy import deepcopy
from collections import Counter
import argparse,sys,zipfile,time

def one(items,why):
    items=list(items)
    check(len(items)==1,'CLUSTER_EXPECTED_ONE '+why)
    return items[0]

def ref(pin):return pin.split('.')[0]
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def unit(v):
    x,y=v
    check(abs(x)+abs(y)>.01,'AMBIGUOUS_SIDE')
    return ((1 if x>0 else -1),0) if abs(x)>abs(y) else (0,(1 if y>0 else -1))
def snap(x):return round(round(x*20)/20,4)
def ceil(x):return math.ceil(x*20-1e-7)/20

def synthesize(b,count):
    parts=b['parts'];g=groups(b);net=dict(links(b));plane=b.get('plane')
    check(not b.get('powerCell') and b.get('legend') and plane,'CLUSTER_NEEDS_GENERIC_PLANE_LEGEND')
    u=one(set(ref(x['anchor']) for x in g),'fixed IC in quality.near')
    check(u in b['fixed'],'FIX_THE_IC')
    origin=b['fixed'][u];mov=set(parts)-set(b['fixed'])
    def pins(k):return [k+'.'+i for i in parts[k]['pads']]
    def ns(k):return {net[i] for i in pins(k)}
    def pad(k):return parts[ref(k)]['pads'][k.split('.')[1]]
    def xy(k,a):return move(footprint(pad(k)),[0,0,a]).centroid.coords[0]
    ic={k:xy(k,origin[2]) for k in pins(u)}
    div=one((x for x in g if x['kind']=='R' and len(x['pins'])==2),'divider near FB')
    upper=one((k for k in div['pins'] if plane not in ns(ref(k))),'upper divider')
    lower=one((k for k in div['pins'] if k!=upper),'lower divider')
    caps=[x for x in g if x['kind']=='C']
    output=one((x for x in caps if x['net'] in ns(ref(upper))),'output bank')
    other=[x for x in caps if x!=output]
    ports=set().union(*(ns(k) for k in b['fixed'] if k!=u))
    supply=one((x for x in other if x['net'] in ports),'input bank connected to fixed port')
    bypass=one((x for x in other if x!=supply and len(x['pins'])==1),'single bypass')
    L=one((k for k in mov if k.startswith('L') and len(pins(k))==2 and ns(k)<=ns(u) and len(ns(k))==2),'bridge inductor')
    switch=[k for k in ic if net[k] in ns(L)]
    side=unit(tuple(ic[output['anchor']][i]-ic[supply['anchor']][i] for i in (0,1)))
    sw=unit(tuple(sum(ic[k][i] for k in switch) for i in (0,1)))
    check(dot(side,sw)==0 and dot(ic[output['anchor']],side)>0>dot(ic[supply['anchor']],side),'CHECK_IC_ORIENTATION')
    axis='X' if sw[0] else 'Y'
    def point(x,y,a):
        return [snap(origin[i]+x*side[i]+y*sw[i]) for i in (0,1)]+[a]
    def angle(k,sign):
        opts=(0,90,180,270) if ref(k) in b.get('rotateRefs',[]) else [b['nativeAngles'][ref(k)]]
        return min(opts,key=lambda a:sign*dot(xy(k,a),side))
    geom={}
    def halves(k,a):
        if (k,a) not in geom:
            spec=dict(parts={k:parts[k]});pos={k:[0,0,a]}
            art=[*ink(spec,pos).values(),*bodies(spec,pos).values(),*[z for n,l,z in copper(spec,pos).values()]]
            l,t,r,h=sh.union_all(art).bounds;size=[max(-l,r),max(-t,h)]
            geom[k,a]=[abs(dot(v,size)) for v in (side,sw)]
        return geom[k,a]
    angles={};used={L}
    legend_cfg=b['legend']
    legend_cfg.setdefault('alignRows',True)
    def prefer(k,sign):
        direction={(1,0):'E',(-1,0):'W',(0,1):'N',(0,-1):'S'}[tuple(sign*v for v in side)]
        legend_cfg.setdefault('prefer',{}).setdefault(k,direction+'NSWE'.replace(direction,''))
    for group,sign in [(supply,-1),(output,1),(div,1),(bypass,1)]:
        for k in group['pins']:
            name=ref(k);check(name in mov-used,'NOT_MOVABLE_OR_SHARED '+name)
            used.add(name);angles[name]=angle(k,sign);prefer(name,sign)
    lp=one((k for k in pins(L) if sum(dot(ic[h],side) for h in switch if net[h]==net[k])>0),'output-side switch')
    angles[L]=angle(lp,-1)
    extra=sorted(mov-used)
    check(len(extra)<=1 and all(k.startswith('R') and len(pins(k))==2 and ns(k)<=ns(u) for k in extra),'UNSUPPORTED_EXTRA_PARTS '+str(extra))
    pull_sign=1
    if extra:
        pg=extra[0]
        pk=one((k for k in pins(pg) if net[k] in {output['net'],supply['net']}),'pullup rail')
        sig=one(ns(pg)-{net[pk]},'pullup signal')
        check(sig not in ns(L)|{plane,bypass['net'],div['net']} and
              sum(n==sig for n in net.values())==2,'UNSUPPORTED_PULLUP_SIGNAL '+sig)
        pull_sign=1 if net[pk]==output['net'] else -1
        angles[pg]=angle(pk,-pull_sign);prefer(pg,pull_sign)
    q=b['quality'];rows=q.setdefault('rows',[])
    for group in (supply,output):
        refs=list(map(ref,group['pins']))
        if len(refs)>1:
            existing=[row for row in rows if set(row[1:])==set(refs)]
            if existing:
                check(existing[0][0]==axis and refs[0] in (existing[0][1],existing[0][-1]),'BANK_AXIS_OR_ANCHOR '+str(existing))
                ordered=existing[0][1:]
                if refs[0]!=ordered[0]:ordered=ordered[::-1]
                group['pins'].sort(key=lambda k:ordered.index(ref(k)))
            else:rows.append([axis]+refs)
    for leg in (upper,lower):
        if not any({a,c}=={div['anchor'],leg} and t<=div['limit'] for a,c,t in q['near']):
            q['near'].append([div['anchor'],leg,div['limit']])
    def sz(k):return halves(k,angles[k])
    def cname(group):return ref(group['pins'][0])
    a,z,h,f,l=cname(supply),cname(output),cname(bypass),ref(upper),ref(lower)
    margin=max(legend_cfg.get('gap',.18),b['rules']['bodyGap'],b['rules']['gap'])
    ux,uy=halves(u,origin[2]);lx,ly=sz(L)
    # Use the actual edge pin coordinates, then step out by the envelope of each courtyard.
    in_edge=max(-dot(c,side) for c in ic.values())
    fy=dot(ic[div['anchor']],sw)
    fx=ceil(ux+max(sz(f)[0],sz(l)[0])+margin+.08)
    low_y=fy-ceil(sz(f)[1]+sz(l)[1]+margin+.1)
    by=low_y-ceil(sz(l)[1]+sz(h)[1]+margin+.1)
    bx=dot(ic[bypass['anchor']],side)+abs(dot(xy(bypass['pins'][0],angles[h]),side))
    start_y=max(dot(ic[output['anchor']],sw),fy+ceil(sz(f)[1]+sz(z)[1]+margin+.09))
    ly0=ceil(uy+ly+margin+.3)
    xout=ceil(max(lx,ux)+sz(z)[0]+margin)
    xin=ceil(max(lx,in_edge)+sz(a)[0]+margin)
    def pitch(group,slack):
        return ceil(2*max(sz(ref(pin))[1] for pin in group['pins'])+margin+slack)
    order=list(dict.fromkeys([bypass['net'],div['net'],*sorted(ns(L)),output['net'],supply['net'],
                             *[n for n in b['order'] if n!=plane],plane]))
    check(set(order)==set(b['order']),'NET_POLICY')
    b['order']=order
    rules=b['rules']
    rules.setdefault('reserveRails',True)
    rules.setdefault('groundTopPenalty',8)
    ground=[k for k in ic if net[k]==plane]
    if ground and plane not in rules['noVia']:
        rules.setdefault('planeTap',max(ground,key=lambda k:footprint(pad(k)).area))
    for group in (supply,output):
        n=group['net']
        trunk=[k for k,v in net.items() if v==n and (ref(k) in b['fixed'] or k in group['pins'])]
        rules.setdefault('trunkPins',{}).setdefault(n,trunk)
        widths=rules.get('preferred',{}).get(n,[])
        if widths:
            rules.setdefault('throughWidth',{}).setdefault(n,max(widths)*.8)
            rules.setdefault('bankWidth',{}).setdefault(n,sorted(widths)[-2 if len(widths)>1 else -1])
    suggestions=[];rejected=Counter();seen=set()
    for i in range(48):
        compact=i%2==0
        slack=0 if compact else (.25,.10,.35)[i%3]
        push=(0,.15,-.10,.05)[(i//3)%4]
        py=pitch(supply,(.65,.55,.85)[i%3])
        x=fx+push
        y=fy+(0,.1,-.1)[(i//12)%3]-(.2 if compact else 0)
        cx=bx+(0,.4,.2,-.2)[i%4]
        cy=by+(y-fy)+(.2 if compact else 0)
        pos={}
        def put(k,x,y):pos[k]=point(x,y,angles[k])
        put(L,0,ly0+(i%2)*.15)
        put(f,x,y);put(l,x,low_y+(y-fy)+(.1 if compact else 0));put(h,cx,cy)
        if extra:put(pg,(cx if i%3!=1 else -in_edge) if pull_sign==1 else -abs(cx)-i%3*.3,
                     cy-ceil(sz(h)[1]+sz(pg)[1]+margin+.2))
        for idx,pin in enumerate(supply['pins']):
            put(ref(pin),-xin+(.25 if compact else 0),(.5-idx)*py if len(supply['pins'])>1 else dot(ic[supply['anchor']],sw))
        for idx,pin in enumerate(output['pins']):
            put(ref(pin),xout-(.15 if compact else 0),start_y+(y-fy)-(.05 if compact else 0)+idx*pitch(output,slack))
        if digest(pos) in seen:continue
        seen.add(digest(pos))
        try:
            full={**b['fixed'],**pos}
            preflight(b,full)
            legend(b,dict(placement=full,vias=[]))
        except ValueError as err:
            rejected[str(err)]+=1;continue
        suggestions.append(pos)
        if len(suggestions)>=count:break
    return suggestions,dict(groups=g,generated=len(seen),rejected=dict(rejected),ready=len(suggestions),order=order)

def main():
    from pcb import start
    from project import extract
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('input','policy','out','baseline'):ap.add_argument('--'+k,required=True)
    ap.add_argument('--count',type=int,choices=range(1,9),default=4)
    a=ap.parse_args();out=start(a.out);t=time.perf_counter()
    p=load(a.policy);old=load(a.baseline)
    with zipfile.ZipFile(a.input) as z:
        check(sum(v.file_size for v in z.infolist())<=96*1024**2,'ARCHIVE_LIMIT')
        raw=z.read(one((k for k in z.namelist() if k.endswith('.epru')),'project'))
    b=extract(raw,p)[0]
    check(not regressions(old,b),'BASELINE '+str(regressions(old,b)))
    check(not required_pairs(b),'MISSING_BYPASS_NEAR')
    candidates,report=synthesize(b,a.count)
    for k in ('banks','spread','packing'):p.pop(k,None)
    for k in ('rules','legend','order','quality'):p[k]=b[k]
    p['candidates']=candidates
    report.update(seconds=round(time.perf_counter()-t,3),baseline=digest(old),status='READY' if candidates else 'BLOCKED',release='BLOCKED')
    save(out/'search.json',report)
    check(candidates,'NO_CLUSTER '+str(report['rejected'])[:250])
    check(not regressions(old,extract(raw,p)[0]),'REGRESSION')
    save(out/'policy.json',p)
    print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':
    try:main()
    except Exception as exc:print('BLOCKED',str(exc)[:400]);sys.exit(2)
