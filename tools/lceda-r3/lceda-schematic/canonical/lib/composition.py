"""Small input contract for local library geometry, without guessed pin offsets."""
from collections import Counter,defaultdict
from copy import deepcopy
from . import devicegeom,plancheck


def rebuild(p):
    p['batches']={'place':[],'route':[]}
    by_ref={v['ref']:v['block'] for v in p['parts']}
    for b in p['blocks']:
        bid=b['id']
        p['batches']['place'].append(dict(name=bid,refs=b['refs']))
        p['batches']['route'].append(dict(name=bid,wires=[],flags=[],labels=[
            i for i,l in enumerate(p['labels']) if by_ref[l['ref']]==bid]))
    p['meta']['planHash']=plancheck.plan_hash(p)
    return p


def expand(recipe,inspect,frame):
    name=recipe['board']
    p={k:deepcopy(frame[k]) for k in ('projectUuid','pageUuid','boardName','schematicName','pageName',
                                       'pageBounds','keepouts','frameEvidence','frameVerified')}
    p.update(schema='schematic-plan/1',board=name,title=recipe.get('title',name),parts=[],blocks=[],
             blocked=deepcopy(recipe.get('blocked',[])),pins={},pinNames={},pinRot={},bodies={},
             labels=[],nc=[],wires=[],flags=[],targetNetlist={},
             meta=dict(schema='schematic-plan/1',board=name,labelLeadByRot={'0':10,'180':30}))
    if inspect.get('status') not in ('OK','PASS',None):
        raise ValueError('INSPECT_INCOMPLETE')
    refs=defaultdict(list)
    values={}
    for ref,part in recipe['parts'].items():
        dev=inspect['devices'][ref]
        if not isinstance(part['value'],str) or not part['value'].strip():
            raise ValueError('EMPTY_VALUE '+ref)
        if part['lcsc'] in values and values[part['lcsc']]!=part['value']:
            raise ValueError('LCSC_VALUE_CONFLICT '+part['lcsc']+' '+ref)
        values[part['lcsc']]=part['value']
        if dev.get('ok') is not True or dev['lcsc']!=part['lcsc'] or dev.get('ref',ref)!=ref:
            raise ValueError('DEVICE_MISMATCH '+ref)
        local=dev['local']
        problems=devicegeom.geometry_problems(local)
        if problems: raise ValueError('BAD_GEOMETRY '+ref+' '+str(problems[0]))
        if set(part['nets'])!=set(local['pins']):
            raise ValueError('PIN_SET_MISMATCH '+ref+' '+str(sorted(set(part['nets'])^set(local['pins']))))
        bid=part.get('block','MAIN')
        refs[bid].append(ref)
        p['parts'].append(dict(ref=ref,lcsc=part['lcsc'],value=part['value'],block=bid,rot=0,x=0,y=0))
        p['pins'][ref]=local['pins'];p['bodies'][ref]=local['body']
        p['pinNames'][ref]=local.get('pinName',{})
        for pin,net in part['nets'].items():
            key=ref+'.'+pin
            if not isinstance(net,str) or net!=net.strip():raise ValueError('NET_INVALID '+key)
            p['targetNetlist'][key]=net
            p['pinRot'][key]=local['pinRot'][pin]
            if not net:p['nc'].append(key)
    p['blocks']=[dict(id=b,refs=v,purpose=b) for b,v in refs.items()]
    counts=Counter(p['targetNetlist'].values())
    for key,n in p['targetNetlist'].items():
        if n and counts[n]==1:
            ref,pin=key.split('.')
            p['labels'].append(dict(ref=ref,pin=pin,net=n,batch=recipe['parts'][ref].get('block','MAIN')))
    return arrange(rebuild(p),recipe)


def arrange(plan,recipe):
    """Reposition from measured absolute geometry. Grid origin is in the usable area above title."""
    if plan.get('wires') or plan.get('flags'): raise ValueError('EXISTING_DRAWING')
    p=deepcopy(plan); parts={x['ref']:x for x in p['parts']}
    if len(parts)!=len(p['parts']): raise ValueError('DUPLICATE_REF')
    rows=[row.split() for row in recipe['rows']]
    if not rows or not max(map(len,rows)):raise ValueError('EMPTY_ROWS')
    dx,dy=recipe.get('pitch',[90,100])
    if any(type(k)!=int or k<20 or k%5 for k in (dx,dy)):raise ValueError('GRID_PITCH: use positive multiples of 5 >=20')
    left,bottom,right,top=p['pageBounds']
    for k in p['keepouts']:
        if k['id']=='TITLE_BLOCK' and k['rect'][1]<=bottom:bottom=max(bottom,k['rect'][3])
    sx=5*round(((left+right)-(max(map(len,rows))-1)*dx)/10)
    sy=5*round(((top+bottom)+(len(rows)-1)*dy)/10)
    axes=recipe.get('axes')
    if axes is not None:
        if not isinstance(axes,list) or len(axes)!=2:raise ValueError('BAD_AXES')
        for axis,n in zip(axes,[max(map(len,rows)),len(rows)]):
            if (not isinstance(axis,list) or len(axis)!=n or axis[0]!=0 or any(type(q)!=int or q%5 for q in axis)
                or any(b-a<20 for a,b in zip(axis,axis[1:]))):raise ValueError('BAD_AXES')
        sx=5*round((left+right-axes[0][-1])/10)
        sy=5*round((top+bottom+axes[1][-1])/10)
    seen=set()
    for j,row in enumerate(rows):
        for i,token in enumerate(row):
            if token=='.':continue
            ref,_,angle=token.partition('@')
            if ref in seen or ref not in parts:raise ValueError('BAD_CELL '+ref)
            seen.add(ref)
            c=parts[ref];rot=int(angle) if angle else c['rot']
            if rot not in (0,90,180,270): raise ValueError('BAD_ROTATION '+ref)
            delta=(rot-c['rot'])%360
            x,y=sx+i*dx,sy-j*dy
            if axes:x,y=sx+axes[0][i],sy-axes[1][j]
            x0,y0=c['x'],c['y']
            local=dict(pins={pn:[u-x0,v-y0] for pn,(u,v) in p['pins'][ref].items()},
                       pinRot={pn:p['pinRot'][ref+'.'+pn] for pn in p['pins'][ref]},
                       body=[v-(x0,y0)[k%2] for k,v in enumerate(p['bodies'][ref])])
            a=devicegeom.to_plan(local,x,y,delta)
            p['pins'][ref]=a['pins'];p['bodies'][ref]=a['bodies']
            p['pinRot'].update({ref+'.'+pn:d for pn,d in a['pinRot'].items()})
            c.update(rot=rot,x=x,y=y)
    if set(parts)!=seen:raise ValueError('MISSING_CELLS '+','.join(sorted(set(parts)-seen)))
    p['meta'].pop('autoplace',None)
    p['meta']['planHash']=plancheck.plan_hash(p)
    return p
