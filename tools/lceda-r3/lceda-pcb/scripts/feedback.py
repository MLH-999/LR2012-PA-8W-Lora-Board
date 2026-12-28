"""Report simultaneous placement conflicts. Suggestions never replace normal preflight."""
from core import check, copper, bodies
from finish import ink, budgets
from itertools import combinations
import math

def brief(b):
    """No candidate coordinates or file identifiers. All dimensions are derived, never authoritative."""
    def outward(g):
        axes=[shape.bounds for shape in g]
        return [op(getattr(math,rounding)(v[j]*1000) for v in axes)/1000
                for j,(op,rounding) in enumerate([(min,'floor')]*2+[(max,'ceil')]*2)]
    pos={ref:b['fixed'].get(ref,[0,0,0]) for ref in b['parts']}
    art=ink(b,pos) if b.get('legend') else {}
    pads=copper(b,pos)
    pkg=bodies(b,pos)
    parts={}
    for ref,part in b['parts'].items():
        fixed=ref in b['fixed']
        cap=[pkg[ref]]+([art[ref]] if ref in art else [])
        contacts={}
        for pid in part['pads']:
            net,_,g=pads[ref+'.'+pid]
            cap.append(g)
            contacts[pid]=[net,round(g.centroid.x,5),round(g.centroid.y,5)]
        angles=[pos[ref][2]] if fixed else ([0,90,180,270] if b.get('legend') and ref in b.get('rotateRefs',[]) else [b.get('nativeAngles',{}).get(ref,0)])
        parts[ref]=dict(fixed=fixed,envelope=outward(cap),pins=contacts,angles=angles)
    leg=b.get('legend') or {}
    return dict(units='mm',coordinates='Y up. Fixed parts use board coordinates. Movable parts use local coordinates at 0 degrees. Rotate CCW then translate.',
                envelope='[left,bottom,right,top] incl. body, pads and library silk. Conservative planning only.',
                pins='[net,x,y] centroids. Output candidates contain only movable refs, each [x,y,degrees].',
                fixed=b['fixed'],outline=b['outline'],keepouts=b.get('keepouts',[]),parts=parts,
                rules=b['rules'],minPadGap=b.get('minPadGap',0),quality=b.get('quality',{}),
                silkGap=leg.get('gap',.18) if leg else None,legendAvoid=leg.get('avoid',[]),
                silk=dict(height=leg.get('height',.76),stroke=leg.get('stroke',.135),
                          bodyMargin=leg.get('bodyMargin',.32),edge=leg.get('edge',.4),
                          alignRows=leg.get('alignRows',False),fixedLabels=leg.get('positions',{}),
                          markBoxes=[[x,y,(len(t)*.9+.12)*s+w,1.16*s+w] for x,y,s,w,t in leg.get('marks',[])]) if leg else None,
                plane=b.get('plane'),order=b['order'],release='BLOCKED')

def inspect_placement(b,pos):
    """Use native pad and silk envelopes, not nominal package dimensions."""
    check(set(pos)==set(b['parts']), 'PLACEMENT_SET')
    rule=b['rules']
    pads=copper(b,pos)
    packages=bodies(b,pos)
    art=ink(b,pos) if b.get('legend') else {}
    silk_gap=(b.get('legend') or {}).get('gap',.18)
    findings=[]
    def report(code,a,x,c,y,limit,tol):
        gap=x.distance(y)
        if gap>=limit-tol:return
        l,h,r,t=x.bounds
        L,H,R,T=y.bounds
        # Translation of second shape, using whole envelopes, intentionally conservative.
        offsets=[(r-L+limit,0),(l-R-limit,0),(0,t-H+limit),(0,h-T-limit)]
        shifts=sorted(offsets,key=lambda u:abs(u[0])+abs(u[1]))
        def away(v):return math.copysign(math.ceil(abs(v)*1000)/1000,v) if v else 0
        findings.append(dict(code=code,items=[a,c],gapMm=round(gap,5),requiredMm=limit,
                             separateSecondMm=[[away(dx),away(dy)] for dx,dy in shifts[:2]]))
    for a,c in combinations(packages,2):
        report('BODY_GAP',a,packages[a],c,packages[c],rule['bodyGap'],1e-6)
    for a,c in combinations(pads,2):
        distinct=a.split('.')[0]!=c.split('.')[0]
        if distinct or pads[a][0]!=pads[c][0]:
            report('PAD_GAP',a,pads[a][2],c,pads[c][2],
                   max(rule['gap'],b.get('minPadGap',0) if distinct else 0),1e-5)
    for a,c in combinations(art,2):
        report('SILK_PAIR',a,art[a],c,art[c],silk_gap,0)
    for a,shape in art.items():
        for k,(_,_,pad) in pads.items():
            if k.split('.')[0]!=a:
                report('SILK_PAD',a,shape,k,pad,silk_gap,0)
    q=budgets(b,dict(placement=pos),None)
    return dict(count=len(findings),conflicts=findings[:64],quality=q['errors'],distances=q['distances'])
