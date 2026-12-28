"""Import measured EDA pads or a DSF sandbox release. Never infer net names from proximity."""
from core import *

def reconcile(board,plan,intent):
    h=digest({k:v for k,v in plan.items() if k!='meta'})
    check(intent['schema']=='pcb-intent/1' and plan['meta']['planHash']==intent['sourcePlanHash']==h,'STALE_SCHEMATIC')
    for k in ['board','projectUuid','pageUuid']:check(plan[k]==intent[k],'MISMATCH '+k)
    pinmap={k+'.'+no:p['net'] for k,c in board['parts'].items() for no,p in c['pads'].items()}
    refs={k:c['lcsc'] for k,c in board['parts'].items()}
    for items in [plan['parts'],intent['parts']]:
        check(len(items)==len(refs) and refs=={c['ref']:c['lcsc'] for c in items},'BOM_MISMATCH')
    check(plan['targetNetlist']==pinmap=={c['ref']+'.'+no:n for c in intent['parts'] for no,n in c['nets'].items()},'PIN_NET_MISMATCH')
    check(not plan.get('blocked') and sorted(plan['nc'])==sorted(k for k,n in pinmap.items() if not n),'NC_OR_BLOCKED')
    return h

def from_dsf(s,c,options):
    check(s['sandboxId']==c['sandboxId'] and s['revision']==c['revision'],'SANDBOX_REVISION')
    a=s['processProfile'];check(a['layerCount']==2,'LAYERS')
    nmap={}
    for net in s['nets']:
        for part in net['nodes']:
            key=(part['ref'],str(part['pin']))
            check(key not in nmap and net['name'],'AMBIGUOUS_NET '+str(key))
            nmap[key]=net['name']
    parts={};origin={};unmapped=[]
    for part in s['parts']:
        k=part['ref'];pads={}
        check(k not in parts and not part.get('blocked') and part['geometrySource']=='EDA_LIB_GET_GEOMETRY','BAD_GEOMETRY '+k)
        origin[k]=[part['x'],part['y'],quarter(part['rotation'])]
        for p in part['pads']:
            key=str(p['number'])
            check(key not in pads and p['shape']=='RECT','UNSUPPORTED_DSF_PAD '+k+'.'+key)
            w,h=p['w'],p['h']
            if quarter(p['rotation'])%180:w,h=h,w
            if (k,key) not in nmap:unmapped.append('UNASSIGNED '+k+'.'+key)
            pads[key]=dict(net=nmap.pop((k,key),''),rect=[p['x'],p['y'],w,h])
        parts[k]=dict(body=[part['w'],part['h']],pads=pads,lcsc=part['lcsc'],footprint=part['footprintName'])
    check(not nmap,'EXTRA_NODES '+str(nmap)[:120])
    trials=[]
    for trial in c['candidates']:
        check(trial['sourceRevision']==s['revision'],'STALE_CANDIDATE')
        if trial['status']!='VALID' or trial['unplaced']:continue
        pos=dict(origin);seen=set()
        for op in trial['operations']:
            ref=op['ref'];to=op['to']
            check(ref in parts and ref not in seen,'BAD_OPERATION')
            pos[ref]=[to['x'],to['y'],quarter(to['rotation'])]
            seen.add(ref)
        check(seen==set(trial['placedRefs']),'PLACEMENT_EVIDENCE')
        trials.append(pos)
    check(trials,'NO_CANDIDATES')
    b=a['board'];r=options['rules']
    check(r['minWidth']>=a['minTrackWidthMm'] and r['gap']>=a['minClearanceMm'] and r['via']>=a['minViaDiameterMm'] and r['drill']>=a['minViaDrillMm'] and r['bodyGap']>=a['courtyardGapMm'] and r['edge']>=b['margin'],'PROFILE_MISMATCH')
    return dict(schema='route-board/1',units='mm',layers=2,outline=[0,0,b['w'],b['h'],0],parts=parts,order=options['order'],
                rules=r,keepouts=options['keepouts'],weights=options.get('weights',{}),isolation=options.get('isolation',[]),
                spread=options.get('spread'),minPadGap=a['minPadClearanceMm'],fixed={},candidates=trials,source='DSF_SIMULATION',proof=[digest(s),digest(c)],
                blockers=unmapped+['DSF_COORDINATE_FRAME','NO_REAL_BOARD_SYNC','NO_FROZEN_PLAN']+([] if a.get('userConfirmed') and c.get('processProfileConfirmed') else ['PROCESS_UNCONFIRMED']))

def convert_pads(raw,parts):
    check(set(raw)==set(parts),'REFERENCE_SET')
    def mm(x):return round(x*.0254,6)
    for ref,c in raw.items():
        pads={}
        for num,n,x,y,rot,pad,*extra in c['pins']:
            key=str(num)
            check(key not in pads,'STACKED_PAD '+ref+'.'+key)
            x,y=mm(x-c['x']),mm(y-c['y'])
            a=quarter(round(rot));q=quarter(round(c['rot']))
            check(abs(rot-round(rot))<.001 and abs(c['rot']-round(c['rot']))<.001,'NON_CARDINAL')
            shape=pad[0]
            if shape=='POLYGON':
                vals=[t for t in pad[1] if t!='L']
                check(all(type(t) in (float,int) for t in vals) and len(vals)%2==0,'POLYGON_ARC')
                # Editor component-pad polygon points are already rotated in board axes.
                info=dict(polygon=list(rotate(Polygon([(mm(u),mm(v)) for u,v in zip(vals[::2],vals[1::2])]),-q,origin=(0,0)).exterior.coords))
            else:
                check(shape in ('RECT','ELLIPSE'),'PAD_SHAPE '+shape)
                w,h=mm(pad[1]),mm(pad[2])
                if (a-q)%180:w,h=h,w
                pt=rotate(Point(x,y),-q,origin=(0,0))
                info=dict(rect=[pt.x,pt.y,w,h])
                if shape=='ELLIPSE':info['circle']=True
            pads[key]=dict(info,net=n,th=bool(extra[0]) if extra else bool(parts[ref].get('through')))
        parts[ref]['pads']=pads
    return parts
