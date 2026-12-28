"""Non-destructive PCB source emission. Only accepts the exact reviewed, empty-track template."""
from core import *
import subprocess,shutil

def records(raw):
    rows=raw.decode('utf-8-sig').splitlines()
    for i,row in enumerate(rows):
        if not row.endswith('|'):
            check(i==len(rows)-1 and row.rstrip().endswith('}'),'RECORD_DELIMITER')
            row=row.rstrip()+'|'
        head,body=row[:-1].split('||',1)
        yield json.loads(head),json.loads(body) if body else None

def serialize(data):
    def js(a):return json.dumps(a,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    return ''.join(js(h)+'||'+(js(v) if v is not None else '')+'|\n' for h,v in data).encode()

def mil(v):return round(v/.0254,5)

def check_blank(rows,b):
    edges=[v for a,v in rows if a['type']=='POLY']
    check(edges,'MISSING_OUTLINE: review policy.outline, then use outline on a copy')
    expect=outline_path(b)
    check(len(edges)==1 and edges[0]['layerId']==11 and edges[0]['path'][0]=='R' and len(edges[0]['path'])==7 and
        all(abs(i-j)<.001 for i,j in zip(edges[0]['path'][1:],expect[1:])),'OUTLINE_MISMATCH')
    if b.get('legend'):
        existing=[v for a,v in rows if a['type']=='STRING' and v['layerId']==3]
        check(not existing,'EXISTING_SILK count='+str(len(existing))+'; use a new clean project, preserve the original')
        for a,v in rows:
            if a['type']!='ATTR':continue
            if v['key']=='Designator':check(not v.get('locked') and v['layerId']==3,'LOCKED_OR_OTHER_LAYER_SILK')
            else:check(v.get('layerId')!=3 or not (v.get('valueVisible') or v.get('keyVisible')),'OTHER_VISIBLE_ATTR')

def outline_path(b):
    x,y,w,h,r=b['outline']
    return ['R',mil(x),mil(y+h),mil(w),mil(h),0,mil(r)]

def generate(b,d,raw):
    check(hashlib.sha256(raw).hexdigest()==b['templateHash'],'TEMPLATE_CHANGED')
    check(audit(b,d)['status']=='PASS','ROUTE_INVALID')
    rows=list(records(raw));types=[h['type'] for h,v in rows]
    check(types.count('DOCHEAD')==1 and rows[0][1]['docType']=='PCB','PCB_ONLY')
    allowed=set('DOCHEAD META PRIMITIVE CANVAS LAYER LAYER_PHYS ACTIVE_LAYER RULE_TEMPLATE RULE SILK_OPTS D3_ATTRIBUTE PREFERENCE PANELIZE NET PAD_NET COMPONENT ATTR RULE_SELECTOR POLY ELE_PLACEHOLDER STRING'.split())
    check(set(types)<=allowed,'NOT_BLANK_OR_UNSUPPORTED '+str(sorted(set(types)-allowed)))
    names={v['parentId']:v['value'] for h,v in rows if h['type']=='ATTR' and v['key']=='Designator'}
    fps={v['parentId']:v['value'] for h,v in rows if h['type']=='ATTR' and v['key']=='Footprint'}
    check(len(names)==len(b['parts']) and set(names.values())==set(b['parts']),'REF_SET')
    check({names[k]:v for k,v in fps.items()}==b['footprintIds'],'FOOTPRINT_ID')
    check_blank(rows,b)
    x,y,w,h,r=b['outline']
    netmap={};shift={};seen=set()
    for head,val in rows:
        key=head.get('id')
        if head['type']=='PAD_NET':
            _,cid,no,*_=json.loads(key)
            pin=names[cid]+'.'+str(no)
            check(pin not in netmap,'DUPLICATE_NATIVE_PAD')
            netmap[pin]=val['padNet']
        if head['type']=='COMPONENT':
            ref=names[key];u,v,a=d['placement'][ref]
            check(ref not in seen and val['layerId']==1 and ((val['angle']-a)%360==0 or (not val.get('locked') and ref in b.get('rotateRefs',[]) and a in (0,90,180,270))),'UNSUPPORTED_POSE '+ref)
            seen.add(ref)
            shift[key]=[mil(u)-val['x'],mil(v)-val['y']]
            if val.get('locked'):check(max(map(abs,shift[key]))<.001,'LOCKED '+ref)
            if (val['angle']-a)%360:check(b.get('legend'),'ROTATION_REQUIRES_LEGEND')
            val.update(x=mil(u),y=mil(v),angle=a)
    check(seen==set(b['parts']) and netmap=={k+'.'+no:p['net'] for k,c in b['parts'].items() for no,p in c['pads'].items()},'NATIVE_NETMAP')
    for head,val in rows:
        if head['type']=='ATTR' and val.get('x') is not None:
            dx,dy=shift[val['parentId']];val['x']+=dx;val['y']+=dy
    ticket=max(a['ticket'] for a,v in rows)+1
    def add(kind,val):
        nonlocal ticket
        ticket+=1
        rows.append((dict(type=kind,ticket=ticket,id=digest([kind,ticket,val])[:16]),dict(partitionId='',groupId=0,locked=False,**val)))
    if b.get('legend'):
        from finish import legend
        labels=legend(b,d)
        refs={q['text']:q for q in labels if q['role']=='ref'}
        def style(q):
            return dict(layerId=3,x=mil(q['x']),y=mil(q['y']),fontFamily='default',fontSize=mil(q['size']),
                        strokeWidth=mil(q['stroke']),bold=0,italic=0,origin='CENTER_MIDDLE',angle=0,
                        reverse=False,expansion=0,mirror=False,specialColor=None)
        for h0,v0 in rows:
            if h0['type']=='STRING' and v0['layerId']==3:raise ValueError('EXISTING_SILK')
            if h0['type']!='ATTR':continue
            if v0['key']=='Designator':
                check(not v0.get('locked') and v0['layerId']==3,'LOCKED_OR_OTHER_LAYER_SILK')
                v0.update(**style(refs[v0['value']]),keyVisible=False,valueVisible=True)
            else:check(v0.get('layerId')!=3 or not (v0.get('valueVisible') or v0.get('keyVisible')),'OTHER_VISIBLE_ATTR')
        for q in labels:
            if q['role']=='mark':add('STRING',dict(**style(q),text=q['text'],zIndex=-1))
    for n,l,x0,y0,x1,y1,width in d['tracks']:
        add('LINE',dict(netName=n,layerId=l,startX=mil(x0),startY=mil(y0),endX=mil(x1),endY=mil(y1),width=mil(width),zIndex=-1))
    for n,u,v,dr,diam in d['vias']:
        add('VIA',dict(netName=n,ruleName='',centerX=mil(u),centerY=mil(v),holeDiameter=mil(dr),viaDiameter=mil(diam),viaType='NORMAL',
                     topSolderExpansion=None,bottomSolderExpansion=None,unusedInnerLayers=[],propagationDelay=0))
    if b.get('plane'):
        n=b['plane'];e=b['rules']['edge']
        check(n in b['order'] and not b['keepouts'],'PLANE_REQUIRES_REVIEW')
        for layer in (1,2):
            add('POUR',dict(netName=n,layerId=layer,width=mil(.2),name=n+'_'+str(layer),order=0,
                 path=[['R',mil(x+e),mil(y+h-e),mil(w-2*e),mil(h-2*e),0,mil(max(0,r-e))]],
                 pourType=dict(pourType='SOLID',fineness=8),keepIsland=False,zIndex=-1))
    rows[0][0]['ticket']=ticket+1
    return serialize(rows)

def readback(raw):
    rows=list(records(raw))
    refs={v['parentId']:v['value'] for h,v in rows if h['type']=='ATTR' and v['key']=='Designator'}
    d=dict(placement={},tracks=[],vias=[])
    for a,v in rows:
        t=a['type']
        def mm(*keys):return [round(v[k]*.0254,6) for k in keys]
        if t=='COMPONENT':d['placement'][refs[a['id']]]=[*mm('x','y'),v['angle']]
        if t=='LINE':d['tracks'].append([v['netName'],v['layerId'],*mm('startX','startY','endX','endY','width')])
        if t=='VIA':d['vias'].append([v['netName'],*mm('centerX','centerY','holeDiameter','viaDiameter')])
    return d

def verify_file(f):
    exe=shutil.which('lceda-pro')
    if not exe:return dict(status='BLOCKED',reason='CLI_MISSING')
    ans=subprocess.run([exe,'format','validate','--file',str(f.resolve()),'--max-problems','6'],capture_output=True,timeout=45)
    result=json.loads(ans.stdout)
    value=result.get('value',{})
    ok=result.get('ok') is True and value.get('ok') is True and value.get('summary',{}).get('error')==0
    return dict(status='PASS' if ok else 'FAIL',summary=value.get('summary'),issues=[p for p in value.get('problems',[]) if p.get('severity')!='info'] if ok else value.get('problems',result.get('error')))
