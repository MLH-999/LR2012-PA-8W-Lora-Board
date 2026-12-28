"""mm, +y upward. Rotations are CCW. Shapes use actual copper, not center distances."""
import json,hashlib,math
from pathlib import Path
from collections import defaultdict
from itertools import combinations
import shapely as sh
from shapely import Point,LineString,Polygon,box
from shapely.affinity import rotate,translate

def check(ok,msg):
    if not ok: raise ValueError(msg)

def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def unique(rows):
    d={}
    for k,v in rows:
        check(k not in d,'DUPLICATE_KEY '+k)
        d[k]=v
    return d

def load(path):
    a=json.loads(Path(path).read_text(encoding='utf-8-sig'),object_pairs_hook=unique)
    digest(a)
    return a

def save(path,obj):
    Path(path).write_text(json.dumps(obj,indent=1,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')

def quarter(a):
    check(a%90==0,'ANGLE '+str(a))
    return int(a%360)

def board_area(b):
    x,y,w,h,r=b['outline']
    check(w>2*r>=0 and h>2*r,'BAD_OUTLINE')
    rect=box(x+r,y+r,x+w-r,y+h-r)
    return rect.buffer(r,quad_segs=32) if r else rect

def move(poly,pose):
    x,y,a=pose
    return translate(rotate(poly,quarter(a),origin=(0,0)),x,y)

def footprint(p):
    if 'polygon' in p:
        g=Polygon(p['polygon'])
    else:
        x,y,w,h=p['rect']
        check(w>0 and h>0,'PAD_SIZE')
        g=box(x-w/2,y-h/2,x+w/2,y+h/2)
        if p.get('circle'):
            check(abs(w-h)<.001,'NON_CIRCULAR')
            g=Point(x,y).buffer(w/2,quad_segs=32)
    check(g.is_valid and g.area>0,'PAD_GEOMETRY')
    return g

def bodies(b,pos):
    out={}
    for k,c in b['parts'].items():
        w,h=c['body']
        check(min(w,h)>0,'BODY_SIZE '+k)
        out[k]=move(box(-w/2,-h/2,w/2,h/2),pos[k])
    return out

def copper(b,pos):
    out={}
    for k,c in b['parts'].items():
        check(c['pads'],'NO_PADS '+k)
        for pad,p in c['pads'].items():
            key=k+'.'+pad
            n=p['net']
            check(isinstance(n,str) and n==n.strip() and not n.startswith('#NC:'),'BAD_NET '+key)
            check(key not in out,'DUPLICATE_PAD '+key)
            out[key]=(n or '#NC:'+key,3 if p.get('th') else 1,move(footprint(p),pos[k]))
    return out

def validate(b,pos):
    check(all(not str(k).startswith('~') and '.' not in k for k in pos),'BAD_REF')
    check(b['schema']=='route-board/1' and b['layers']==2 and b['units']=='mm','EXPECTED_2L_MM')
    check(set(pos)==set(b['parts']) and len(pos)>0,'PLACEMENT_SET')
    check(all(v==pos[k] for k,v in b['fixed'].items()),'FIXED_MOVED')
    r=b['rules']
    check(.025<=r['step']<=.5 and 0<r['minWidth']<=r['width'] and min(r['gap'],r['edge'],r['bodyGap'],r['annular'])>0,'INVALID_RULES')
    check(r['via']>=r['drill']+2*r['annular']-1e-7 and r['drill']>0,'VIA_RULE')
    check(0<r.get('viaCost',20) and r.get('viaPad',.1)>=0,'VIA_COST_OR_PAD_GAP')
    check(len(set(b['order']))==len(b['order']),'DUPLICATE_NET')
    check('keepouts' in b and all(len(x)==4 and x[2]>x[0] and x[3]>x[1] for x in b['keepouts']),'KEEPOUT')
    area=board_area(b);pads=copper(b,pos);bs=bodies(b,pos)
    check(len(pads)<=450,'BOARD_TOO_LARGE')
    ns={v[0] for v in pads.values() if not v[0].startswith('#NC:')}
    check(ns==set(b['order']) and set(r['widths'])<=ns and set(r['noVia'])<=ns,'NET_POLICY '+str(sorted(ns^set(b['order']))))
    check(all(r['minWidth']<=w for w in r['widths'].values()),'WIDTH_RULE')
    for k,g in bs.items():
        check(area.covers(g),'BODY_EDGE '+k)
        for ko in b['keepouts']: check(not g.intersects(box(*ko)),'BODY_KEEPOUT '+k)
    for a,c in combinations(bs,2):
        check(bs[a].distance(bs[c])>=r['bodyGap']-1e-6,'BODY_GAP '+a+' '+c)
    for k,(_,_,g) in pads.items():
        check(area.buffer(-r['edge']).covers(g),'PAD_EDGE '+k)
        for ko in b['keepouts']:check(not g.intersects(box(*ko)),'PAD_KEEPOUT '+k)
    for i,j in combinations(pads,2):
        if pads[i][0]!=pads[j][0] or i.split('.')[0]!=j.split('.')[0]:
            d=pads[i][2].distance(pads[j][2])
            check(d>=max(r['gap'],b.get('minPadGap',0) if i.split('.')[0]!=j.split('.')[0] else 0)-1e-5,'PAD_GAP %s %s %.4f'%(i,j,d))
    return pads

def shapes(board,pos,lines,vias):
    items=[(k,n,l,g,0) for k,(n,l,g) in copper(board,pos).items()]
    for i,(n,l,x,y,u,v,w) in enumerate(lines):
        items.append(('~T'+str(i),n,l,LineString([(x,y),(u,v)]),w/2))
    for i,(n,x,y,h,d) in enumerate(vias):
        items.append(('~V'+str(i),n,3,Point(x,y),d/2))
    return items

def audit(b,design):
    pos=design['placement'];lines=design['tracks'];vias=design['vias']
    check(all(type(v) in (int,float) and math.isfinite(v) for line in lines+vias for v in line[1:]),'BAD_TRACK_VALUE')
    pads=validate(b,pos);rules=b['rules'];gap=rules['gap']
    nodes=shapes(b,pos,lines,vias)
    parent=list(range(len(nodes)))
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]];i=parent[i]
        return i
    errs=[]; lengths=defaultdict(float);minGap=math.inf
    margin=board_area(b).buffer(-rules['edge'])
    for i,(n,l,x,y,u,v,w) in enumerate(lines):
        check(l in (1,2) and n in b['order'] and w>=rules['widths'].get(n,rules['width'])-1e-6,'TRACK_RULE '+str(i))
        dx,dy=abs(u-x),abs(v-y)
        check(dx+dy>0 and min(dx,dy,abs(dx-dy))<1e-5,'TRACK_ANGLE '+str(i))
        lengths[n]+=math.hypot(dx,dy)
    for i,(n,x,y,h,d) in enumerate(vias):
        check(n in b['order'] and n not in rules['noVia'] and h>=rules['drill'] and d>=rules['via'] and d-h>=rules['annular']*2-1e-6,'VIA_RULE '+str(i))
    for i,(a,na,la,ga,ra) in enumerate(nodes):
        if not margin.covers(ga.buffer(ra) if ra else ga):errs.append(['EDGE',a])
        for ko in b['keepouts']:
            if ga.distance(box(*ko))<ra+gap-1e-6:errs.append(['KEEPOUT',a])
        for j in range(i):
            c,nc,lc,gc,rc=nodes[j]
            if not la&lc:continue
            d=ga.distance(gc)-ra-rc
            if na!=nc:
                minGap=min(minGap,d)
                if d<gap-1e-5:errs.append(['SHORT' if d<=0 else 'CLEARANCE',a,c,round(d,5)])
            else:
                if a.startswith('~V') and (c in pads or c.startswith('~V')) and d<rules.get('viaPad',.1)-1e-6:errs.append(['VIA_PAD',a,c])
                if d<=1e-7:parent[root(i)]=root(j)
    groups=defaultdict(lambda:defaultdict(list))
    for i,(key,n,*_) in enumerate(nodes):
        groups[n][root(i)].append(key)
    for n,trees in groups.items():
        if len(trees)>1:
            errs.append(['OPEN',n,[[k for k in v if k in pads] or v[:2] for v in trees.values()]])
    for a,c,dist in b.get('isolation',[]):
        check(a in groups and c in groups,'UNKNOWN_ISOLATION')
        measured=min(g.distance(h)-r-s for _,n,_,g,r in nodes if n==a for _,m,_,h,s in nodes if m==c)
        if measured<dist-1e-5:errs.append(['ISOLATION',a,c,round(measured,4),dist])
    return dict(narrowLength={n:round(sum(math.hypot(x-u,y-v) for name,l,x,y,u,v,w in lines if n==name and w<max(ws)),3) for n,ws in rules.get('preferred',{}).items()},status='PASS' if not errs else 'FAIL',errors=errs,tracks=len(lines),vias=len(vias),pads=len(pads),nets=len(b['order']),length=round(sum(lengths.values()),3),
                lengthByNet={n:round(v,3) for n,v in lengths.items()},minGap=round(minGap,4) if math.isfinite(minGap) else None)
