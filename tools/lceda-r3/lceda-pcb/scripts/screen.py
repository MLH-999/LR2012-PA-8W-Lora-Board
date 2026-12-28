"""Cheap preflight before net search. A preflight pass does not imply routability."""
from core import *
from finish import budgets,legend
from grouping import advice
from pathlib import Path
import argparse,zipfile,sys

def regressions(old,b):
    # Compare to a reviewed input. Locked positions may differ between genuinely new EDA snapshots.
    errors=[]
    def err(*a):errors.append(list(a))
    for k in ('outline','keepouts','footprintIds','plane'):
        if old.get(k)!=b.get(k):err('BASE_CHANGED',k)
    if old.get('minPadGap',0)>b.get('minPadGap',0):err('RULE_LOOSENED','minPadGap')
    if old.get('sourcePlanHash') and b.get('sourcePlanHash') and old['sourcePlanHash']!=b['sourcePlanHash']:err('PLAN_CHANGED')
    if not old.get('legend') or not old.get('quality'):err('BASE_MISSING_LEGEND_OR_QUALITY')
    if set(old['parts'])!=set(b['parts']):err('PART_SET')
    for k,a in old['parts'].items():
        c=b['parts'].get(k,{})
        for f in ('pads','lcsc','body'):
            if a.get(f)!=c.get(f):err('PART_CHANGED',k,f)
        if a.get('topPrinting',[])!=c.get('topPrinting',[]):err('LIBRARY_SILK_CHANGED',k)
    oq=old.get('quality',{});q=b.get('quality',{})
    for a,c,w in oq.get('near',[]):
        if not any({a,c}=={u,v} and 0<t<=w for u,v,t in q.get('near',[])):err('NEAR_REMOVED_OR_LOOSENED',a,c,w)
    for row in oq.get('rows',[]):
        if row not in q.get('rows',[]):err('ROW_REMOVED',row)
    for k,t in oq.get('maxLength',{}).items():
        if q.get('maxLength',{}).get(k,math.inf)>t:err('LENGTH_LOOSENED',k)
    for n,w,t in oq.get('neck',[]):
        if not any(a==n and i>=w and j<=t for a,i,j in q.get('neck',[])):err('NECK_LOOSENED',n,w)
    for a,c,t in old.get('isolation',[]):
        if not any({a,c}=={i,j} and v>=t for i,j,v in b.get('isolation',[])):err('ISOLATION_LOOSENED',a,c)
    r=old['rules'];s=b['rules']
    if r.get('planeTap') and r['planeTap']!=s.get('planeTap'):err('PLANE_TAP_CHANGED')
    if (old.get('legend') or {}).get('alignRows') and not (b.get('legend') or {}).get('alignRows'):err('LABEL_ALIGNMENT_REMOVED')
    for k in ('gap','edge','minWidth','width','drill','via','annular','bodyGap','viaPad'):
        if s.get(k,.1 if k=='viaPad' else 0)<r.get(k,.1 if k=='viaPad' else 0):err('RULE_LOOSENED',k)
    for k in old['order']:
        if s['widths'].get(k,s['width'])<r['widths'].get(k,r['width']):err('WIDTH_LOOSENED',k)
    if set(r['noVia'])-set(s['noVia']):err('NO_VIA_REMOVED')
    if old.get('legend'):
        leg=b.get('legend') or {}
        if not leg:err('LEGEND_REMOVED')
        for box in old['legend'].get('avoid',[]):
            if box not in leg.get('avoid',[]):err('LEGEND_AVOID_REMOVED',box)
        from collections import Counter
        def marks(cfg):
            return Counter((text,size,stroke) for _,_,size,stroke,text in cfg.get('marks',[]))
        if marks(old['legend'])-marks(leg):err('MARK_REMOVED_OR_CHANGED')
        for k,val in dict(edge=.4,gap=.18,bodyMargin=.32,height=.76,stroke=.135).items():
            if leg.get(k,val)<old['legend'].get(k,val):err('LEGEND_LOOSENED',k)
    return errors

def required_pairs(b):
    # For the DSJ profile use functional pins, irrespective of net names or capacitor numbering.
    missing=[]
    for ref,c in b['parts'].items():
        if c.get('lcsc')!='C15483':continue
        for pins in [('10','11'),('4','5'),('1',)]:
            keys={ref+'.'+k for k in pins}
            rail=c['pads'][pins[0]]['net']
            ground=c['pads']['2' if pins==('1',) else '15']['net']
            caps={r+'.'+num for r,dev in b['parts'].items() if r.startswith('C') and
                {a['net'] for a in dev['pads'].values()}=={rail,ground}
                for num,p in dev['pads'].items() if p['net']==rail}
            if not any(((a in keys and z in caps) or (z in keys and a in caps)) and 0<lim and math.isfinite(lim)
                       for a,z,lim in b.get('quality',{}).get('near',[])):
                missing.append(['CAP_DISTANCE_REQUIRED',sorted(keys),sorted(caps)])
    return missing

def angles(b,pos,pads):
    """Report angle alternatives for two-terminal parts linking two local IC nets."""
    result={}
    for k,part in b['parts'].items():
        if len(part['pads'])!=2 or k in b['fixed']:continue
        pp=list(part['pads'].values());ns=[p['net'] for p in pp]
        if len(set(ns))<2 or b.get('plane') in ns or '' in ns:continue
        ends=[[g.centroid for r,(net,l,g) in pads.items() if r.split('.')[0].startswith('U') and net==n] for n in ns]
        if not all(ends):continue
        x,y,a=pos[k];cost={}
        for angle in (0,90,180,270):
            seg=[]
            for i,p in enumerate(pp):
                center=move(footprint(p),[x,y,angle]).centroid
                seg.append(LineString([center,min(ends[i],key=center.distance)]))
            cost[angle]=(int(seg[0].crosses(seg[1])),round(sum(s.length for s in seg),3))
        best=min(cost,key=lambda angle:(*cost[angle],angle!=a))
        result[k]=dict(current=a,recommended=best,straightCrossing=bool(cost[a][0]),costs=cost)
    return result

def plane_tap_issue(b):
    tap=b['rules'].get('planeTap')
    if tap is None or tap is False:return None
    net=b.get('plane')
    surface=[key+'.'+pid for key,part in b['parts'].items() for pid,pad in part['pads'].items()
             if net and pad['net']==net and not pad.get('th')]
    if not isinstance(tap,str) or tap not in surface or net in b['rules']['noVia']:
        return ['BAD_PLANE_TAP','use a reviewed surface pad key on the plane, not a boolean',
                sorted(surface)[:12], 'via forbidden' if net in b['rules']['noVia'] else 'review exposed pad']

def preflight(b,pos,advice=False):
    tap=plane_tap_issue(b)
    if tap:raise ValueError('BAD_PLANE_TAP '+str(tap[1:]))
    check(not set(b.get('rotateRefs',[]))-set(b['parts']),'UNKNOWN_ROTATE_REF')
    check(set(pos)==set(b['parts']),'PLACEMENT_SET')
    changed={k for k,a in b.get('nativeAngles',{}).items() if (pos[k][2]-a)%360}
    locked=changed.intersection(b.get('lockedRefs',[]))
    check(not locked,'LOCKED '+str(sorted(locked)))
    missing=changed.difference(b.get('rotateRefs',[])) if b.get('legend') else changed
    check(not missing,'UNSUPPORTED_POSE '+str(sorted(missing))+' review rotateRefs and legend')
    pads=validate(b,pos)
    dummy=dict(placement=pos,tracks=[],vias=[])
    q=budgets(b,dummy,None)
    if q['errors']:raise ValueError('QUALITY '+str(q['errors']))
    if b.get('legend'):legend(b,dummy,static=True)
    return dict(distances=q['distances'],angles=angles(b,pos,pads) if advice else {})

def scan(b,old=None):
    from router import layouts
    flags=regressions(old,b) if old else []
    flags+=required_pairs(b)
    tap=plane_tap_issue(b)
    if tap:flags.append(tap)
    rows=[];seen=set()
    for i,(layout,kind) in enumerate(layouts(b)):
        row=dict(candidate=i,kind=kind);rows.append(row)
        try:
            check(layout is not None,kind)
            check(not set(layout)&set(b['fixed']),'FIXED_OVERRIDE')
            pos={**b['fixed'],**layout};key=digest(pos)
            check(key not in seen,'DUPLICATE_PLACEMENT');seen.add(key)
            if set(b['parts'])==set(pos):
                row['rotationChanges']=sorted(k for k,a in b.get('nativeAngles',{}).items() if (pos[k][2]-a)%360)
                row['angles']=angles(b,pos,copper(b,pos))
                row['advice']=advice(b,copper(b,pos))
            row['distances']=preflight(b,pos)['distances']
            row['status']='READY'
            if b.get('legend'):
                # Greedy label order may change after vias. This is an early warning only.
                try:legend(b,dict(placement=pos,tracks=[],vias=[]))
                except ValueError as exc:row['legendRisk']=str(exc)
        except ValueError as e:
            row.update(status='REJECTED',reason=str(e))
            if str(e).startswith(('PAD_GAP ','BODY_GAP ','SILK_','QUALITY ')):
                from feedback import inspect_placement
                try:row['detail']=inspect_placement(b,pos)
                except (KeyError,ValueError,TypeError) as exc:row['detailError']=str(exc)[:150]
    ready=sum(x['status']=='READY' for x in rows)
    warnings=[['VACUOUS_NECK',n,w] for n,w,t in b.get('quality',{}).get('neck',[]) if w<=b['rules']['widths'].get(n,b['rules']['width'])]
    warnings.extend(['LEGEND_BEFORE_ROUTING',r['candidate'],r['legendRisk']] for r in rows if 'legendRisk' in r)
    if not rows and not flags:warnings.append(['BASELINE_ONLY','No candidates. Review board.json, then generate placements and screen again.'])
    return dict(status='READY' if ready and not flags else 'BLOCKED',blockers=flags,warnings=warnings,ready=ready,placements=rows,release='BLOCKED')

def main():
    from project import extract
    from pcb import start
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ('input','policy','out','baseline'):parser.add_argument('--'+k,required=k!='baseline')
    a=parser.parse_args();out=start(a.out)
    with zipfile.ZipFile(a.input) as z:
        keys=[k for k in z.namelist() if k.lower().endswith('.epru')]
        check(len(keys)==1 and sum(f.file_size for f in z.infolist())<=96*1024**2,'INVALID_ARCHIVE')
        b,_,_=extract(z.read(keys[0]),load(a.policy))
    status=scan(b,load(a.baseline) if a.baseline else None)
    save(out/'board.json',b);save(out/'screen.json',status)
    if not status['blockers']:
        from feedback import brief
        save(out/'brief.json',brief(b))
    print(json.dumps(status,ensure_ascii=False)[:1200])
    return 0 if status['status']=='READY' else 2

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:print('BLOCKED',str(e)[:300]);sys.exit(2)
