"""Topology normalization and drafting for y-up schematic-plan/1. No editor I/O."""
from collections import defaultdict,Counter
import math
from . import geometry_engine, plancheck, offline, clearance, layout_compact


def points(w):
    p=w['pts']
    return list(zip(p[::2],p[1::2]))


def segments(wires):
    for w in wires:
        ps=points(w)
        for a,b in zip(ps,ps[1:]):
            yield w['net'],a,b


def branches(wires):
    """Union collinear overlaps, split at T vertices. Never infer a junction at an X."""
    nets=defaultdict(list)
    for n,a,b in segments(wires):
        if a!=b:
            if a[0]!=b[0] and a[1]!=b[1]:
                raise ValueError('WIRE_DIAGONAL')
            nets[n].append(tuple(sorted((a,b))))
    result=[]
    for net,lines in sorted(nets.items()):
        vertices={pt for edge in lines for pt in edge}
        edges=set()
        for a,b in lines:
            on=sorted(p for p in vertices if a[0]<=p[0]<=b[0] and a[1]<=p[1]<=b[1])
            edges.update(zip(on,on[1:]))
        adj=defaultdict(set)
        for a,b in edges:
            adj[a].add(b)
            adj[b].add(a)
        # Decompose into simple branches. T ends become real endpoints in every incident branch.
        while edges:
            a,b=min(edges,key=lambda e:(all(len(adj[v])==2 for v in e),e))
            if len(adj[a])==2 and len(adj[b])!=2:
                a,b=b,a
            path=[a]
            while True:
                edges.remove(tuple(sorted((a,b))))
                path.append(b)
                if len(adj[b])!=2: break
                c=next(iter(adj[b]-{a}))
                if tuple(sorted((b,c))) not in edges: break
                a,b=b,c
            simple=[path[0]]
            for a,b,c in zip(path,path[1:],path[2:]):
                if not (a[0]==b[0]==c[0] or a[1]==b[1]==c[1]):
                    simple.append(b)
            simple.append(path[-1])
            result.append(dict(net=net,pts=[q for p in simple for q in p],why='continuous '+net,batch=None))
    return result


def groups(wires):
    """Group by actual shared vertices AND name. Distant branches never get a shared source group."""
    buckets=defaultdict(list)
    for i,w in enumerate(wires):
        for a in points(w):
            buckets[w['net'],a].append(i)
    done=set()
    for i,w in enumerate(wires):
        if i in done: continue
        stack=[i]; ids=[]
        while stack:
            k=stack.pop()
            if k in done: continue
            ids.append(k);done.add(k)
            for a in points(wires[k]):
                stack.extend(buckets[w['net'],a])
        yield sorted(ids)


def junctions(wires):
    degree=Counter((net,v) for net,a,b in segments(wires) for v in (a,b))
    return sorted([v for (_,v),d in degree.items() if d>=3])


def metrics(p):
    wires=p['wires']
    lengths=[math.dist(a,b) for _,a,b in segments(wires)]
    turns=sum((a[0]==b[0])!=(b[0]==c[0]) for w in wires for ps in [points(w)]
              for a,b,c in zip(ps,ps[1:],ps[2:]))
    notices=geometry_engine.audit(p)['notices']
    xs=[x['xy'] for x in notices if x.get('code')=='WIRE_CROSSING']
    return dict(crossings=len(xs),corners=turns,length=round(sum(lengths),2),
                shortSegments=sum(d<9.99 for d in lengths),junctions=len(junctions(wires)),
                trees=sum(1 for _ in groups(wires)),pinLabels=len(p.get('labels',[])),
                segments=len(lengths))


def box(a,b):
    return min(a[0],b[0]),min(a[1],b[1]),max(a[0],b[0]),max(a[1],b[1])


def width(t):
    return 3+sum(7.5 if ord(c)>255 else 5.0 for c in str(t))


def body(p,ref):
    # Include the outer pin row and the printed pin numbers even on small library bboxes.
    x0,y0,x1,y1=p['bodies'][ref]
    if len(p['pins'][ref])>2:
        for pin,(x,y) in p['pins'][ref].items():
            if p['pinRot'][ref+'.'+pin] in (0,180):
                y0=min(y0,y-7);y1=max(y1,y+7)
            else:
                x0=min(x0,x-7);x1=max(x1,x+7)
    return x0,y0,x1,y1


def lettering(p):
    """Allocate visible ref/value pairs and the sole wire name per tree, in EDA units."""
    fixed=[body(p,r) for r in p['bodies']]+[k['rect'] for k in p['keepouts']]
    pb=p['pageBounds']
    for ref,pm in p['pins'].items():
        x,y,r,t=body(p,ref)
        for pin,(a,b) in pm.items():
            u,v=min(max(a,x),r),min(max(b,y),t)
            fixed.append(box((a,b),(u,v)))
            if len(pm)>2:
                if p['pinRot'][ref+'.'+pin] in (0,180):
                    fixed.append(box((min(a,u),b-2),(max(a,u),b+8)))
                else: fixed.append(box((a-6,min(b,v)),(a+6,max(b,v))))
    wires=p['wires']
    fixed.extend(box(a,b) for _,a,b in segments(wires))
    for f in p['flags']:fixed.append((f['x']-10,f['y'],f['x']+10,f['y']+19))
    from .textmodel import label_text_box
    for l in p['labels']:
        rect,_=label_text_box(p,l)
        if rect:fixed.append(rect)
        fixed.append(box(*offline.label_auto_wire(p,l)))
    def safe(q):
        return (pb[0]+2<=q[0] and pb[1]+2<=q[1] and q[2]<=pb[2]-2 and q[3]<=pb[3]-2
                and all(clearance._gap(q,b)>=1.5 for b in fixed))
    positions={}
    for part in sorted(p['parts'],key=lambda c:(-len(p['pins'][c['ref']]),c['ref'])):
        ref=part['ref']
        x0,y0,x1,y1=body(p,ref); x=(x0+x1)/2;y=(y0+y1)/2
        w=max(width(ref),width(part['value'])); h=20
        candidates=[]
        for d in (5,10,15,20,25,30,35,40):
            for shift in (0,10,-10,20,-20):
                for i,(a,b) in enumerate(((x1+d,y-h/2+shift),(x0-d-w,y-h/2+shift),
                        (x-w/2+shift,y1+d),(x-w/2+shift,y0-d-h))):
                    q=(a,b,a+w,b+h)
                    cost=d+abs(shift)*.7+((i+2)%4 if part['rot']%180==0 else i)*2
                    candidates.append((cost,q))
        q=next((q for _,q in sorted(candidates) if safe(q)),None)
        if not q:raise ValueError('TEXT_NO_SPACE '+ref)
        fixed.append(q);positions[ref]=[round(v,3) for v in q]
    captions=[]
    for ids in groups(wires):
        net=wires[ids[0]]['net']; w=width(net)
        options=[]
        foreign=[box(u,v) for n,u,v in segments(wires) if n!=net]
        for _,a,b in segments([wires[i] for i in ids]):
            mx,my=(a[0]+b[0])/2,(a[1]+b[1])/2
            for u,v in (a,b):
                if a[1]==b[1]:
                    x=u+3 if u==max(a[0],b[0]) else u-3-w
                    options.append((2,(x,v-4.5,x+w,v+4.5)))
                else:
                    y=v+3 if v==max(a[1],b[1]) else v-12
                    options.append((4,(u-w/2,y,u+w/2,y+9)))
            for d in [3,5,8]:
                for s in (0,5,-5,10,-10,15,-15):
                    for i,(x,y) in enumerate(((mx-w/2+s,my+d),(mx-w/2+s,my-d-9),
                                                  (mx+d,my-4.5+s),(mx-d-w,my-4.5+s))):
                        penalty=(i>=2)!=(a[0]==b[0])
                        rect=(x,y,x+w,y+9)
                        nearest=clearance._gap(rect,box(a,b))
                        if nearest>8: continue
                        if any(l-nearest<rect[2] and r+nearest>rect[0] and btm-nearest<rect[3] and top+nearest>rect[1] and clearance._gap(rect,(l,btm,r,top))<nearest-.01 for l,btm,r,top in foreign):
                            continue
                        options.append((d+abs(s)+penalty*20+i*.5-min(100,math.dist(a,b))*.05,(x,y,x+w,y+9)))
        q=next((q for _,q in sorted(options) if safe(q)),None)
        if not q:raise ValueError('NET_TEXT_NO_SPACE '+net+' '+str(wires[ids[0]]['pts'][:4]))
        fixed.append(q);captions.append(dict(net=net,indices=ids,box=list(q)))
    return dict(parts=positions,nets=captions)


def best(plan, buses=(), attempts=4, max_crossings=None, rails=None):
    from .autoroute import autoroute
    if plan.get('wires') or plan.get('flags'):
        raise ValueError('EXISTING_DRAWING: inspect with audit, do not overwrite')
    if set(buses)-set(plan['targetNetlist'].values()):
        raise ValueError('UNKNOWN_BUS: '+str(sorted(set(buses)-set(plan['targetNetlist'].values()))))
    clusters={}
    for i,keys in enumerate(rails or []):
        if not isinstance(keys,list) or len(keys)!=len(set(keys)):raise ValueError('BAD_RAIL_GROUP '+str(keys))
        names={plan['targetNetlist'][k] for k in keys}
        if not keys or len(names)!=1 or not names.issubset(buses) or any(k in clusters for k in keys):
            raise ValueError('BAD_RAIL_GROUP '+str(keys))
        clusters.update({k:i for k in keys})
    records=[]; winner=None;bestscore=None
    variants=[(15,6,False,120),(10,4,False,190),(28,8,False,100),(14,5,True,0),(40,9,False,150),(0,2,False,0)]
    for cost,turn,center,span in variants[:attempts]:
        cfg=dict(routeCrossPenalty=cost,routeTurnPenalty=turn,routeCentral=center,cleanTrees=True,
                 routeLead=20 if cost in (15,10) else 15,routeGroups=clusters,
                 routeIslandLimits={n:(min(95,span) if n=='GND' else span) for n in buses} if span else {})
        r,v=autoroute(plan,cfg)
        item=dict(index=len(records),policy=cfg);records.append(item)
        if r is None:
            item.update(error=v.get('errorCode'),reason=v.get('blockedReason'),pin=v.get('failedPin'),net=v.get('failedNet'))
            for key in ('diagnostics','failedGoalNeighborState','validateIssues'):
                if key in v:item[key]=v[key][:5] if isinstance(v[key],list) else v[key]
            continue
        try:
            r['draft']=lettering(r)
            r['wireMode']='tree-v1'
        except ValueError as e:
            item.update(error=str(e));continue
        r['meta']['planHash']=plancheck.plan_hash(r)
        q=layout_compact.evaluate(r)
        if not q['ok']:
            detail=dict(codes=q['failCodes'])
            if q['nearIntentViolations']:detail['near']=q['nearIntentViolations'][:4]
            if q['validationCodes']:detail['issues']=q['validationCodes'][:4]
            if q['checks']['bodyOverlaps']:detail['overlaps']=q['checks']['bodyOverlaps'][:4]
            if not q['checks']['maxBlockGapOk']:detail['gap']=[q['maxBlockGapPair'],q['maxBlockGap'],q['thresholds']['maxBlockGap']]
            if not q['checks']['envelopeRatioOk']:detail['ratio']=[q['envelopeRatio'],q['thresholds']['maxLayoutEnvelopeRatio']]
            item.update(error='LAYOUT_SPREAD',reason=detail);continue
        m=metrics(r);item['metrics']=m
        if max_crossings is not None and m['crossings']>max_crossings:
            item.update(error='CROSSING_BUDGET',reason=dict(actual=m['crossings'],limit=max_crossings));continue
        score=round(m['crossings']*150+m['corners']*17+m['shortSegments']*9+m['length']+m['trees']*70,2)
        item['cost']=score
        if bestscore is None or score<bestscore:
            bestscore=score;winner=(r,item)
        if not m['crossings'] and m['corners']<=len(r['parts']): break
    report={'trials':records,'status':'BLOCKED'}
    if winner:
        r,item=winner
        assert r['targetNetlist']==plan['targetNetlist'] and r['nc']==plan['nc']
        issues,_=plancheck.validate_plan(r)
        if issues:
            report['issues']=issues[:4];return None,report
        report.update(selected=item['index'],metrics=item['metrics'],status='OFFLINE_OK',planHash=r['meta']['planHash'])
        return r,report
    return None,report
