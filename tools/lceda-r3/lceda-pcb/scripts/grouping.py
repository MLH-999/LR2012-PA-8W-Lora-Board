"""Group local feedback and bypass devices by actual pad nets, never by polarity guesses."""
from core import *

def links(b):
    for ref,c in b['parts'].items():
        for pin,p in c['pads'].items():
            yield ref+'.'+pin,p['net']

def groups(b):
    nets=dict(links(b));gnd=b.get('plane')
    out=[];seen=set()
    for a,c,limit in b.get('quality',{}).get('near',[]):
        if c.startswith('U'):a,c=c,a
        if not a.startswith('U') or nets.get(a)!=nets.get(c) or not nets.get(a) or nets[a]==gnd:continue
        kind=c[0]
        if kind not in ('R','C') or (a,kind) in seen:continue
        seen.add((a,kind))
        members=[]
        for key,net in nets.items():
            if key[0]!=kind or net!=nets[a]:continue
            ref=key.split('.')[0]
            pads=b['parts'][ref]['pads']
            if len(pads)!=2 or len({p['net'] for p in pads.values()})!=2:continue
            if kind=='C' and gnd not in {p['net'] for p in pads.values()}:continue
            members.append(key)
        if c not in members:continue
        members=[c]+sorted(set(members)-{c})
        out.append(dict(anchor=a,net=nets[a],kind=kind,pins=members,limit=limit))
    return out

def advice(b,pads):
    warnings=[]
    for q in groups(b):
        a=q['anchor'];m=q['pins'];net=q['net']
        if len(m)<2:continue
        refs={k.split('.')[0] for k in m}
        if q['kind']=='C' and not any(refs<=set(row[1:]) for row in b['quality'].get('rows',[])):
            warnings.append(['CHECK_CAP_BANK',net,sorted(refs)])
        for k in m:
            gap=round(pads[k][2].centroid.distance(pads[a][2].centroid),3)
            if q['kind']=='R' and gap>q['limit']:
                warnings.append(['CHECK_DIVIDER',net,a,k,gap,q['limit']])
            if q['kind']=='C' and gap>2*q['limit']:
                warnings.append(['REMOTE_CAP',net,a,k,gap])
    return warnings

def stats(trials):
    routes=[t for t in trials if t.get('stage')=='route']
    return dict(records=len(trials),placements=len({t['candidate'] for t in trials}),
                preflightRejected=sum(t.get('stage')=='preflight' and t['status']=='FAIL' for t in trials),
                routeAttempts=len(routes),routePassed=sum(t['status']=='PASS' for t in routes))

def metrics(b,d):
    from collections import Counter
    m=defaultdict(float)
    for n,l,x,y,u,v,w in d['tracks']:
        if l==2:m[n]+=math.hypot(x-u,y-v)
    return dict(bottomMm={n:round(v,3) for n,v in m.items()},viasByNet=dict(Counter(t[0] for t in d['vias'])))
