"""Clearance-aware top legend layout, and explicit engineering budgets."""
from core import *
from html import escape

def budgets(b,d,metrics):
    pos=d['placement'];r=b.get('quality',{})
    check(set(r)<=set(('rows','near','maxLength','neck')),'UNKNOWN_QUALITY_OPTION')
    pads=copper(b,pos)
    def distance(a,c):
        return round(pads[a][2].centroid.distance(pads[c][2].centroid),4)
    out={};errors=[]
    for a,c,limit in r.get('near',[]):
        key=a+' / '+c
        out[key]=distance(a,c)
        if out[key]>limit:errors.append(['TOO_FAR',key,out[key],limit])
    for row in r.get('rows',[]):
        axis=row[0];refs=row[1:]
        check(len(refs)>=2 and axis in ('X','Y'),'QUALITY_ROW')
        xy=[pos[k] for k in refs]
        along='XY'.index(axis)
        span=[p[1-along] for p in xy]
        steps=[q[along]-p[along] for p,q in zip(xy,xy[1:])]
        if max(span)-min(span)>.01 or max(steps)-min(steps)>.01 or len(set(p[2] for p in xy))!=1:
            errors.append(['BANK_ALIGNMENT',refs])
    if metrics is None:return dict(distances=out,errors=errors)
    for name,limit in r.get('maxLength',{}).items():
        check(name in b['order'] and limit>0,'LENGTH_KEY '+name)
        if metrics['lengthByNet'].get(name,float('inf'))>limit:errors.append(['LENGTH_BUDGET',name,limit])
    thin={}
    for n,w,limit in r.get('neck',[]):
        check(n in b['order'] and w>0 and limit>=0,'UNKNOWN_RAIL '+n)
        thin[n]=round(sum(math.hypot(a-c,j-k) for net,l,a,j,c,k,width in d['tracks'] if net==n and width<w-1e-6),3)
        if thin[n]>limit:errors.append(['NARROW_BUDGET',n,thin[n],limit])
    return dict(status='FAIL' if errors else 'PASS',errors=errors,distances=out,narrowMm=thin)

def ink(b,pos):
    # Import the board library's actual stroke width, path, arc and rotation, in mm.
    artwork={}
    for ref,detail in b['parts'].items():
        shapes=[]
        for width,path in detail.get('topPrinting',[]):
            p=path[:];check(len(p)>=5 and p[2] in ('L','ARC'),'UNSUPPORTED_SILK_PATH '+ref)
            if p[2]=='L':
                xy=p[:2]+p[3:];check(len(xy)%2==0,'SILK_PATH')
                pts=list(zip(xy[0::2],xy[1::2]))
            else:
                check(len(p)==6 and 0<abs(p[3])<360,'SILK_ARC')
                x,y,_,deg,x1,y1=p
                theta=math.radians(deg);c=.5/math.tan(.5*theta)
                a=(x+x1)*.5-(y1-y)*c;f=(y+y1)*.5+(x1-x)*c
                rad=math.hypot(x-a,y-f);alpha=math.atan2(y-f,x-a)
                nn=math.ceil(abs(deg)/5)
                pts=[(a+rad*math.cos(alpha+theta*t/nn),f+rad*math.sin(alpha+theta*t/nn)) for t in range(nn+1)]
            trace=LineString([(u*.0254,v*.0254) for u,v in pts])
            shapes.append(move(trace.buffer(width*.0127+.002),pos[ref]))
        if shapes:artwork[ref]=sh.union_all(shapes)
    return artwork

def legend(b,d,static=False):
    cfg=b['legend'];pos=d['placement'];pads=copper(b,pos)
    check(set(cfg)<=set(('edge','gap','bodyMargin','marks','height','stroke','positions','prefer','avoid','alignRows')),'UNKNOWN_LEGEND_OPTION')
    check(set(cfg.get('positions',{}))<=set(pos) and set(cfg.get('prefer',{}))<=set(pos) and cfg.get('bodyMargin',.32)>=0,'LEGEND_POLICY')
    area=board_area(b).buffer(-cfg.get('edge',.4))
    margin=cfg.get('gap',.18)
    check(margin>0 and cfg.get('edge',.4)>0,'LEGEND_MARGIN')
    refs={k:sh.union_all([g]+[poly for key,(_,_,poly) in pads.items() if key.split('.')[0]==k]).envelope.buffer(cfg.get('bodyMargin',.32),join_style=2) for k,g in bodies(b,pos).items()}
    ban=[*refs.values(),*[Point(x,y).buffer(diam/2) for _,x,y,_,diam in d['vias']],*[box(*v) for v in b['keepouts']+cfg.get('avoid',[])]]
    printing=ink(b,pos)
    viaHoles=[Point(x,y).buffer(diam/2) for _,x,y,_,diam in d['vias']]
    for key,g in printing.items():
        for name,(_,_,pad) in pads.items():
            if name.split('.')[0]!=key:check(g.distance(pad)>=margin,'SILK_PAD '+key+' '+name)
        for other,z in printing.items():
            if other>key:check(g.distance(z)>=margin,'SILK_PAIR '+key+' '+other)
        check(all(g.distance(h)>=margin for h in viaHoles),'SILK_VIA '+key)
        check(area.covers(g),'SILK_EDGE '+key)
    ban+=list(printing.values())
    items=[]
    index=sh.STRtree(ban)
    initial=len(ban)
    def place(role,text,size,stroke,spots):
        check(text and text.isascii() and text.isprintable() and size>=.65 and stroke>=.12,'LEGEND_FONT '+text)
        # Conservative estimate in mm, then check again in editor with actual fonts.
        w=(len(text)*.9+.12)*size+stroke
        h=size*1.16+stroke
        for x,y in spots:
            x,y=round(x,5),round(y,5)
            rect=box(x-w/2,y-h/2,x+w/2,y+h/2)
            nearby=index.query(box(x-w/2-margin,y-h/2-margin,x+w/2+margin,y+h/2+margin))
            if (area.covers(rect) and all(rect.distance(ban[j])>=margin for j in nearby)
                    and all(rect.distance(g)>=margin for g in ban[initial:])):
                ban.append(rect)
                items.append(dict(role=role,text=text,x=round(x,5),y=round(y,5),size=size,stroke=stroke,bounds=[round(v,5) for v in rect.bounds]))
                return
        raise ValueError('SILK_NO_ROOM '+text)
    for x,y,s,st,word in cfg.get('marks',[]):
        place('mark',word,s,st,[(x,y)])
    def candidates(key):
        if key in cfg.get('positions',{}):
            yield cfg['positions'][key];return
        x,y,_=pos[key]
        l,t,r,u=refs[key].bounds
        for delta in [0,.35,.7,1.05,1.4,1.7,2,2.4,2.8,3.2]:
            for side in cfg.get('prefer',{}).get(key,'NSEW'):
                for slide in [0,.35,-.35,.7,-.7]:
                    v=.75+delta
                    yield {'N':(x+slide,u+v),'S':(x+slide,t-v),'W':(l-v-.4,y+slide),'E':(r+v+.4,y+slide)}[side]
        # Crowded corners: stay local and respect the allowed sides.
        for radius in range(4,14):
            for side in cfg.get('prefer',{}).get(key,'NSEW'):
                for step in range(4,radius+1):
                    v=.75+.25*(radius-step)
                    for slide in (step*.25,-step*.25):
                        yield {'N':(x+slide,u+v),'S':(x+slide,t-v),'W':(l-v-.4,y+slide),'E':(r+v+.4,y+slide)}[side]
    done=set()
    for key in sorted(cfg.get('positions',{})):
        place('ref',key,cfg.get('height',.76),cfg.get('stroke',.135),candidates(key))
        done.add(key)
    if static:return items
    if cfg.get('alignRows'):
        for axis,*members in b['quality'].get('rows',[]):
            if done.intersection(members):continue
            i=1-'XY'.index(axis)
            sides='WE' if i==0 else 'NS'
            pref=cfg.get('prefer',{}).get(members[0],sides)
            options=list(dict.fromkeys(v for v in pref+sides if v in sides))
            # Preserve legacy sites. If blocked by a via or mark, keep a
            # common axis and each text inside its own half-pitch window.
            along=1-i
            max_shift=min(1.5,min(abs(pos[a][along]-pos[c][along]) for a,c in zip(members,members[1:]))*.49)
            def sites():
                for side in options:
                    for step in range(9):
                        yield side,step*.22,[0]
                moves=[0]+[s*j*.1 for j in range(1,int(max_shift*10)+1) for s in (1,-1)]
                for step in range(31):
                    for side in options:
                        yield side,step*.1,moves
            for side,delta,moves in sites():
                positive=side in 'NE'
                edge=(max if positive else min)(refs[k].bounds[i+2*positive] for k in members)
                offset=(1.15 if i==0 else .75)+delta
                start=len(items);obstacles=len(ban)
                try:
                    for k in members:
                        pt=pos[k][:2];pt[i]=edge+(offset if positive else -offset)
                        spots=[(pt[0]+i*v,pt[1]+(1-i)*v) for v in moves]
                        place('ref',k,cfg.get('height',.76),cfg.get('stroke',.135),spots)
                except ValueError:
                    del items[start:];del ban[obstacles:];continue
                done.update(members);break
            else:raise ValueError('SILK_ROW_NO_ROOM '+str(members))
    for key in sorted(set(pos)-done):
        place('ref',key,cfg.get('height',.76),cfg.get('stroke',.135),candidates(key))
    return items

def verify_legend(b,d,raw):
    from native import records,mil
    labels=legend(b,d)
    todo=list(labels)
    for h,v in records(raw):
        if h['type']=='ATTR' and v.get('key')=='Designator':key=('ref',v['value'])
        elif h['type']=='STRING' and v.get('layerId')==3:key=('mark',v['text'])
        else:continue
        match=next((i for i,x in enumerate(todo) if key==(x['role'],x['text']) and
            all(abs(v[a]-mil(x[b]))<.0001 for a,b in [('x','x'),('y','y'),('fontSize','size'),('strokeWidth','stroke')])),None)
        check(match is not None and v['layerId']==3 and v['origin']=='CENTER_MIDDLE' and v['angle']==0 and v.get('valueVisible',True) and not v.get('keyVisible',False) and not v.get('mirror') and not v.get('reverse') and v.get('fontFamily')=='default','SILK_READBACK '+str(key))
        todo.pop(match)
    check(not todo,'MISSING_SILK')
    return labels

def preview(b,d,labels,layer=1,silk=True,highlight=''):
    pads=copper(b,d['placement']);x,y,w,h,r=b['outline']
    items=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x-.15} {-y-h-.15} {w+.3} {h+.3}" width="1640" height="{1640*(h+.3)/(w+.3):.1f}">',
           f'<rect x="{x}" y="{-y-h}" width="{w}" height="{h}" rx="{r}" fill="#0b3537"/>',
           '<g transform="scale(1 -1)" stroke-linejoin="round" stroke-linecap="round">']
    def shape(g,col,stroke='none'):
        pts=' '.join(f'{u},{v}' for u,v in g.exterior.coords)
        items.append(f'<polygon points="{pts}" fill="{col}" stroke="{stroke}" stroke-width=".05"/>')
    def circle(u,v,r,c):
        items.append(f'<circle cx="{u}" cy="{v}" r="{r}" fill="{c}"/>')
    if layer==1:
        for g in bodies(b,d['placement']).values():shape(g,'#103f40')
    colors={'SW1':'#f59a54','SW2':'#f59a54','FB':'#d8a3f0','GND':'#57c7ab','VIN':'#eb805c','VOUT':'#77c0ed','PG':'#c3e0e1'}
    for n,l,a,j,c,k,t in d['tracks']:
        if l!=layer:continue
        color=colors.get(n,'#7cbdb1') if not highlight or n==highlight else '#356060'
        items.append(f'<path d="M{a},{j}L{c},{k}" stroke="{color}" stroke-width="{t}"/>')
    for key,(n,l,g) in pads.items():
        if not l&layer:continue
        shape(g,'#edc47e' if not highlight or n==highlight else '#477073')
        if l==3:circle(g.centroid.x,g.centroid.y,.46,'#071e24')
    for n,a,j,dr,di in d['vias']:
        circle(a,j,di/2,'#a3dec4' if n=='GND' else '#df9868');circle(a,j,dr/2,'#08222a')
    if layer==1:
        if silk and any(c.get('topPrinting') for c in b['parts'].values()):
            for g in ink(b,d['placement']).values():
                for part in sh.get_parts(g):
                    rings=[part.exterior,*part.interiors]
                    path=''.join('M'+'L'.join(f'{a:.4f},{c:.4f}' for a,c in ring.coords)+'Z' for ring in rings)
                    items.append(f'<path d="{path}" fill-rule="evenodd" fill="#f3f4cf"/>')
        else:
            for k,g in bodies(b,d['placement']).items():shape(g,'none','#d0e1ce')
    items.append('</g>')
    if silk:
        for q in labels:
            word=escape(q['text']);size=q['size']*1.22
            items.append(f'<text x="{q["x"]}" y="{-q["y"]+size*.34}" font-size="{size}" font-weight="bold" font-family="Arial" text-anchor="middle" fill="#fffcda">{word}</text>')
    return ''.join(items+['</svg>'])
