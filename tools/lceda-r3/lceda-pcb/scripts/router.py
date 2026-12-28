"""Deterministic dual-layer grid routing. Re-audit all paths in continuous space."""
from core import *
from heapq import heappop,heappush
import numpy as np

DIR=[(1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1),(0,-1),(1,-1)]
EXPANSION_LIMIT=24000

class Grid:
    def __init__(self,b,pads):
        self.b=b; self.pads=pads
        self.r=b['rules'];self.s=s=self.r['step']
        x,y,w,h,_=b['outline']
        check(w*h/s**2<3500000 and max(w,h)/s<6000,'GRID_TOO_LARGE')
        self.x=np.arange(math.ceil(x/s),math.floor((x+w)/s)+1)*s
        self.y=np.arange(math.ceil(y/s),math.floor((y+h)/s)+1)*s
        self.w=len(self.x);self.h=len(self.y)
        self.area=board_area(b);self.cache={}
        self.fixed=[(n,l,g,0,True) for n,l,g in pads.values()]
        self.bank_pads={id(g) for k,(n,l,g) in pads.items() if k.startswith('C') and n==b.get('plane')}
        self.fixed.extend(('',3,box(*ko),0,True) for ko in b['keepouts'])
        self.lines=[];self.vias=[]
        self.ink_mask=None

    def protect_ink(self,pos):
        if not self.b.get('legend'):return
        from finish import ink
        self.ink_mask=np.zeros((self.h,self.w),dtype=bool)
        margin=self.r['via']/2+self.b['legend'].get('gap',.18)
        for artwork in ink(self.b,pos).values():self.paint(self.ink_mask,artwork,margin)

    def paint(self,a,g,margin):
        g=g.buffer(margin+.001,quad_segs=16)
        x,y,u,v=g.bounds
        i,j=self.x.searchsorted([x,u+.00001])
        k,t=self.y.searchsorted([y,v+.00001])
        if i<j and k<t:a[k:t,i:j]|=sh.intersects_xy(g,self.x[i:j],self.y[k:t,None])

    def mask(self,net,w):
        r=self.r; vr=r['via']/2
        space=r['gap']; safety=.19*self.s
        def edge(d):
            if d not in self.cache:
                if self.b['outline'][-1]==0:
                    x,y,u,v=self.area.bounds;e=r['edge']+d+.001
                    self.cache[d]=(self.x<=x+e)|(self.x>=u-e)|(self.y[:,None]<=y+e)|(self.y[:,None]>=v-e)
                else:self.cache[d]=~sh.contains_xy(self.area.buffer(-r['edge']-d-.001),self.x,self.y[:,None])
            return self.cache[d].copy()
        forbidden=edge(w/2)
        self.no=np.stack((forbidden,forbidden.copy()))
        self.drills=edge(vr)
        if self.ink_mask is not None:self.drills|=self.ink_mask
        for n,l,g,m,obj in self.fixed:
            gap=max([space]+[d for a,b,d in self.b.get('isolation',[]) if {a,b}=={net,n}])
            if n!=net:
                for layer in (0,1):
                    if l&(layer+1):
                        # Reserve a full rail at through holes, while allowing neck-down at dense IC pads.
                        w0=r.get('throughWidth',{}).get(net,w) if obj and l==3 else w
                        if id(g) in self.bank_pads:w0=max(w0,r.get('bankWidth',{}).get(net,w))
                        self.paint(self.no[layer],g,m+max(w,w0)/2+gap+safety)
            if obj or n!=net:
                self.paint(self.drills,g,m+vr+(gap if n!=net else r.get('viaPad',.1)))
        self.noVia=net in r['noVia']
        self.net=net;self.width=w
        self.plane_bias=self.r.get('groundTopPenalty',0) if net==self.b.get('plane') else 0
        check(0<=self.plane_bias<=20,'GROUND_PENALTY')

    def ports(self,key):
        _,l,g=self.pads[key];c=g.centroid
        i,j=round((c.x-self.x[0])/self.s),round((c.y-self.y[0])/self.s)
        # A long SMD pad is conducting over its full area. For a budget retry
        # use crosshair sites in its inner half, never a drill or a pad corner.
        if l==1 and self.net in getattr(self,'inner_ports',()) and key!=self.r.get('planeTap'):
            left,low,right,high=g.bounds
            good=set()
            for dx,dy in [(1,0),(0,1)]:
                span=min(12,math.ceil(((right-left) if dx else (high-low))/(4*self.s)))
                for t in range(-span,span+1):
                    x,y=i+t*dx,j+t*dy
                    if not (0<=x<self.w and 0<=y<self.h) or self.no[0,y,x]:continue
                    if abs(self.x[x]-c.x)>(right-left)/4 or abs(self.y[y]-c.y)>(high-low)/4:continue
                    if g.contains(Point(self.x[x],self.y[y])):good.add((x,y,0))
            if good:return good
        for dx,dy in [(0,0)]+DIR:
            x,y=i+dx,j+dy
            if 0<=x<self.w and 0<=y<self.h and not self.no[0,y,x] and g.covers(Point(self.x[x],self.y[y])):
                return {(x,y,z) for z in range(2) if (l&(z+1)) and not self.no[z,y,x]}
        raise ValueError('NO_PORT '+key+' '+self.net)

    def search(self,starts,tree):
        origin=min(starts)
        tx,ty,_=min(tree,key=lambda v:((v[0]-origin[0])**2+(v[1]-origin[1])**2,v))
        q=[];prev={};dist={};expanded=0;closed=set()
        for v in sorted(starts):
            dist[v]=0;prev[v]=None;heappush(q,(0,0,v,9))
        while q:
            _,cost,v,last=heappop(q)
            if dist[v]<cost or v in closed:continue
            closed.add(v)
            if v in tree:
                path=[]
                while v is not None:
                    path.append(v);v=prev[v]
                return path
            expanded+=1
            if expanded>EXPANSION_LIMIT:break
            x,y,z=v
            for d,(dx,dy) in enumerate(DIR+[(0,0)]):
                i,j=x+dx,y+dy;k=z
                if d==8:
                    if self.noVia or self.drills[y,x]:continue
                    k=1-z;inc=round(self.r.get("viaCost",20)/self.s)
                else:
                    inc=(14 if d%2 else 10)+(16 if last<8 and last!=d else 0)+(1 if z else self.plane_bias)
                if not (0<=i<self.w and 0<=j<self.h) or self.no[k,j,i]:continue
                uv=(i,j,k);new=cost+inc
                if uv in closed or new>=dist.get(uv,10**12):continue
                ax,ay=abs(tx-i),abs(ty-j)
                h=10*max(ax,ay)+4*min(ax,ay)
                dist[uv]=new;prev[uv]=v
                heappush(q,(new+1.55*h,new,uv,d))
        raise ValueError('NO_PATH '+self.net+' '+str(expanded))

    def commit(self,path):
        compact=[path[0]]
        for a,b,c in zip(path,path[1:],path[2:]):
            if any(i+k!=2*j for i,j,k in zip(a,b,c)):compact.append(b)
        if len(path)>1:compact.append(path[-1])
        def mm(v):return round(float(v),6)
        for (i,j,l),(k,t,z) in zip(compact,compact[1:]):
            x,y,u,v=map(mm,[self.x[i],self.y[j],self.x[k],self.y[t]])
            if l!=z:
                d=self.r['via']
                self.vias.append([self.net,x,y,self.r['drill'],d])
                self.fixed.append((self.net,3,Point(x,y),d/2,True))
                self.paint(self.drills,Point(x,y),d+self.r.get('viaPad',.1))
            else:
                self.lines.append([self.net,l+1,x,y,u,v,self.width])
                self.fixed.append((self.net,l+1,LineString([(x,y),(u,v)]),self.width/2,False))

    def tap_plane(self,tree):
        """Give the exposed pad an explicit way down. Never put a drill in a pad."""
        key=self.r['planeTap']
        check(not self.noVia and key in self.pads and self.pads[key][0]==self.net and
              self.pads[key][1]==1,'BAD_PLANE_TAP')
        starts=self.ports(key)
        check(starts<=tree,'PLANE_TAP_ROOT')
        x,y,_=min(starts)
        # Search only a local window. Candidate holes already exclude foreign copper and ink.
        limit=math.ceil((max(self.pads[key][2].bounds[2+i]-self.pads[key][2].bounds[i]
                             for i in (0,1))*.5+1.4)/self.s)
        holes={(i,j,0) for i in range(max(0,x-limit),min(self.w,x+limit+1))
                       for j in range(max(0,y-limit),min(self.h,y+limit+1))
                       if not self.drills[j,i] and not self.no[:,j,i].any() and
                       (i-x)**2+(j-y)**2<=limit**2}
        check(holes,'NO_LOCAL_PLANE_TAP '+key)
        path=self.search(starts,holes)
        a,c,_=path[0]
        check(len(path)<=2*limit+1,'PLANE_TAP_DETOUR')
        path.insert(0,(a,c,1))
        self.commit(path);tree.update(path)

    def route(self,net):
        keys=[k for k,v in self.pads.items() if v[0]==net]
        if len(keys)<2:return
        self.mask(net,self.r['widths'].get(net,self.r['width']))
        keys.sort(key=lambda k:(not k.startswith('U'),k))
        tap=net==self.b.get('plane') and self.r.get('planeTap')
        if tap:
            check(tap in keys,'BAD_PLANE_TAP')
            keys.remove(tap);keys.insert(0,tap)
        ends={key:self.ports(key) for key in keys}
        tree=ends.pop(keys[0])
        if tap:self.tap_plane(tree)
        priority=self.r.get('trunkPins',{}).get(net,[])
        check(set(priority)<=set(keys),'BAD_TRUNK '+net)
        while ends:
            def nearest(key):
                x,y,_=min(ends[key])
                return (0 if key in priority else 1),min((x-i)**2+(y-j)**2 for i,j,z in tree),key
            k=min(ends,key=nearest)
            try:
                if (net in getattr(self,'from_pad',()) and len(tree)>len(ends[k])):
                    path=self.search(ends[k],tree)[::-1]
                else:
                    path=self.search(tree,ends[k])
            except ValueError as e:raise ValueError(str(e)+' '+keys[0]+' to '+k)
            self.commit(path)
            tree.update(path);tree.update(ends.pop(k))

def solve(b,pos,order,*,grid_step=None,inner_ports=(),from_pad=()):
    pads=validate(b,pos)
    check(sorted(order)==sorted(b['order']),'ORDER')
    if b.get('powerCell'):
        from powercell import cell
        for off,pitch,gap in b['powerCell']['choices']:
            q,t,v=cell(b,off,pitch,.75,gap)
            if {**b['fixed'],**q}==pos:return dict(placement=pos,tracks=t,vias=v)
        raise ValueError('UNKNOWN_CELL_POSE')
    search_board=b if grid_step is None else dict(b,rules=dict(b['rules'],step=grid_step))
    g=Grid(search_board,pads);g.protect_ink(pos)
    g.inner_ports=inner_ports
    g.from_pad=from_pad
    for n in order:
        if n==b.get('plane') and b['rules'].get('reserveRails'):
            # Widen audited power traces before searching for ground. Reserve the actual expanded widths.
            pre=dict(placement=pos,tracks=g.lines,vias=g.vias)
            widen(b,pre)
            it=iter(g.lines)
            for i,(net,l,shape,rad,obj) in enumerate(g.fixed):
                if not obj:
                    row=next(it)
                    check(net==row[0] and l==row[1],'TRACK_ORDER')
                    g.fixed[i]=(net,l,shape,row[-1]/2,obj)
        g.route(n)
    return dict(placement=pos,tracks=g.lines,vias=g.vias)

def widen(b,d):
    """Expand where licensed by the net policy and free copper. Preserve neck-downs in report."""
    r=b['rules'];targets=r.get('preferred',{})
    if not targets:return
    nodes=shapes(b,d['placement'],d['tracks'],d['vias'])
    offset=len(nodes)-len(d['tracks'])-len(d['vias'])
    margin=board_area(b).buffer(-r['edge'])
    for i,line in enumerate(d['tracks']):
        key,n,l,g,rad=nodes[offset+i]
        for w in sorted(targets.get(n,[]),reverse=True):
            if w<=2*rad:break
            if not margin.covers(g.buffer(w/2)) or any(g.distance(box(*ko))<w/2+r['gap'] for ko in b['keepouts']):continue
            if any(g.distance(h)<w/2+s+max([r['gap']]+[v for a,c,v in b.get('isolation',[]) if {a,c}=={n,m}])+.002
                   for _,m,z,h,s in nodes if n!=m and l&z):continue
            nodes[offset+i]=(key,n,l,g,w/2);line[-1]=w;break

def layouts(b):
    if b.get('powerCell'):
        from powercell import cell
        check(b['powerCell']['name']=='DSJR13-R' and b.get('quality') and b.get('legend'),'CELL_PROFILE_REQUIRED')
        for off,pitch,gap in b['powerCell']['choices']:
            yield cell(b,off,pitch,.75,gap)[0],'DSJR13-R'
        return
    if b.get('packing'):
        from placer import build
        for pitch in b['packing']['gaps']:
            try:yield build(b,pitch),'pack-'+str(pitch)
            except ValueError as e:yield None,str(e)
    for pos in b.get('candidates',[]):yield pos,'input'
    for assembly in b.get('banks',[]):
        pos=dict(b['fixed'])
        for row in assembly:
            ox,oy,_=pos[row['from']]
            dx,dy=row['offset'];sx,sy=row.get('pitch',[0,0])
            for i,k in enumerate(row['refs']):
                check(k not in pos,'DUPLICATE '+k)
                pos[k]=[round(ox+dx+i*sx,5),round(oy+dy+i*sy,5),quarter(row['angle'])]
        yield {k:v for k,v in pos.items() if k not in b['fixed']},'banks'

def compete(b,attempts=2):
    records=[];winner=None;score=math.inf
    from screen import preflight
    seen=set()
    queue=list(layouts(b)); check(queue,'NO_CANDIDATES')
    def spread(placement,kind,i):
        if kind=='input' and b.get('spread'):
            cfg=b['spread'];x,y,_={**b['fixed'],**placement}[cfg['anchor']]
            for factor in cfg['factors']:
                check(1<factor<=2,'SPREAD_FACTOR')
                repair={k:([round(x+(u-x)*factor,5),round(y+(v-y)*factor,5),a] if k in cfg['movable'] else [u,v,a]) for k,(u,v,a) in placement.items()}
                queue.append((repair,'spread-%d-x%s'%(i,factor)))
    for i,(placement,kind) in enumerate(queue):
        if placement is None:
            records.append(dict(candidate=i,layout='invalid',stage='preflight',status='FAIL',reason=kind));continue
        check(not set(placement)&set(b['fixed']),'FIXED_OVERRIDE')
        # Normalize only floating point noise far below the file's six-decimal mm representation.
        def exact(v):return round(v,6) if abs(round(v,6)-v)<1e-10 else v
        pos={**b['fixed'],**{k:[exact(x),exact(y),a] for k,(x,y,a) in placement.items()}}
        order=list(b['order'])
        key=digest(pos)
        if key in seen:
            records.append(dict(candidate=i,layout=kind,status='FAIL',stage='preflight',reason='DUPLICATE_PLACEMENT'));continue
        seen.add(key)
        try:preflight(b,pos)
        except ValueError as err:
            records.append(dict(candidate=i,layout=kind,status='FAIL',stage='preflight',reason=str(err)))
            spread(placement,kind,i)
            continue
        orders=set()
        pitch=b['rules']['step']
        inner=()
        reverse=()
        for step in range(1 if b.get('powerCell') else attempts):
            strategy=(tuple(order),pitch,inner,reverse)
            if strategy in orders:break
            orders.add(strategy)
            rec=dict(candidate=i,attempt=step,order=order[:],layout=kind,stage='route',
                     gridStep=pitch,innerPadNets=list(inner),searchFromPad=list(reverse))
            records.append(rec)
            try:
                design=solve(b,pos,order,grid_step=pitch,inner_ports=inner,from_pad=reverse)
                if not b.get('powerCell'):widen(b,design)
                m=audit(b,design)
                rec.update(m)
                if m['status']=='PASS':
                    from finish import budgets,legend
                    extra=0
                    if b.get('quality'):
                        qual=budgets(b,design,m);rec['quality']=qual
                        check(not qual['errors'],'QUALITY '+str(qual['errors'][:3]))
                        extra=sum(qual['distances'].values())+sum(qual['narrowMm'].values())
                    if b.get('legend'):rec['labels']=len(legend(b,design))
                    cost=extra+m['length']+5*m['vias']+.25*m['tracks']+sum(
                        m['lengthByNet'].get(n,0)*f for n,f in b.get('weights',{}).items())
                    rec['cost']=round(cost,3)
                    if cost<score:winner=design;score=cost;winner['choice']=[i,step]
                    break
            except ValueError as err:
                msg=str(err);rec.update(status='FAIL',reason=msg)
                if msg.startswith('QUALITY '):
                    issues=rec['quality']['errors']
                    if not all(e[0] in ('LENGTH_BUDGET','NARROW_BUDGET') for e in issues):break
                    rec['overruns']=[]
                    for e in issues:
                        actual=rec['lengthByNet'][e[1]] if e[0]=='LENGTH_BUDGET' else e[2]
                        rec['overruns'].append(dict(rule=e[0],net=e[1],actualMm=actual,
                                                    limitMm=e[-1],overMm=round(actual-e[-1],5)))
                    if not inner:inner=tuple(sorted({e[1] for e in issues}))
                    elif set(inner)!=set(order):inner=tuple(sorted(order))
                    else:break
                    continue
                if not msg.startswith(('NO_PORT','NO_PATH')):break
                net=msg.split(' ',2)[2] if msg.startswith('NO_PORT') else next((n for n in sorted(order,key=len,reverse=True) if msg.startswith('NO_PATH '+n+' ')),order[0])
                if msg.startswith('NO_PORT') and pitch>.1:
                    pitch=max(.05,round(pitch/2,6))
                    continue
                # A broad tree can exhaust the expansion limit. Reverse the
                # frontier on a bounded retry, retaining the same copper rules.
                if msg.startswith(f'NO_PATH {net} {EXPANSION_LIMIT+1} ') and net not in reverse:
                    reverse=tuple(sorted((*reverse,net)))
                    continue
                # If the reverse pass itself stalled, restore normal direction
                # when promoting the blocked net. Do not carry a bad search over.
                if net in reverse:reverse=tuple(n for n in reverse if n!=net)
                if msg.startswith('NO_PORT') and net==b.get('plane') and not inner:
                    inner=tuple(sorted(order))
                    reverse=tuple(sorted(set(reverse)|{net}))
                    continue
                if order.index(net)>0:order.remove(net);order.insert(0,net);continue
            order=order[1:]+order[:1]
        if rec.get('status')!='PASS':spread(placement,kind,i)
    return winner,records
