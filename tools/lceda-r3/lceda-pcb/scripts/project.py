"""Read a one-board unencrypted EPRO2. Never change input, remove tracks, upload or order."""
from native import *
from inputs import reconcile
import zipfile,sys
from pcb import start,run,EX

def split(raw):
    docs=[]; cursor=0
    for row in raw.splitlines(keepends=True):
        if row.startswith(b'{"type":"DOCHEAD"'):
            if docs:docs[-1][2]=cursor
            v=json.loads(row.strip()[:-1].split(b'||',1)[1])
            docs.append([v,cursor,len(raw)])
        cursor+=len(row)
    return docs

def extract(data,policy,*,preparing_outline=False):
    docs=split(data);fps={};devices={};boards=[];printing={}
    for doc,i,j in docs:
        t=doc['docType'];uid=doc['uuid']
        if t=='PCB':boards.append((uid,i,j))
        if t=='FOOTPRINT':
            deck=list(records(data[i:j]))
            fps[uid]=[(a['id'],v) for a,v in deck if a['type']=='PAD']
            if policy.get('legend'):
                printing[uid]=[]
                for a,v in deck:
                    if not v or v.get('layerId')!=3:continue
                    if a['type']=='ATTR' and not v.get('valueVisible') and not v.get('keyVisible'):continue
                    check(a['type']=='POLY' and v.get('width',0)>0,'UNSUPPORTED_SILK '+uid+' '+a['type'])
                    printing[uid].append([v['width'],v['path']])
        if t=='DEVICE':
            devices[uid]=next(v['attributes'] for a,v in records(data[i:j]) if a['type']=='META')
    check(len(boards)==1,'ONE_PCB_REQUIRED')
    uid,i,j=boards[0];rows=list(records(data[i:j]))
    for a,v in rows:
        if a['type']=='PREFERENCE':v.setdefault('preferenceConfig',{})
        if a['type']=='PRIMITIVE':v.setdefault('display',True)
        check(a['type'] not in ['LINE','POUR','POURED','VIA','FILL','ARC','REGION','PAD'],'BOARD_NOT_EMPTY '+a['type'])
        if a['type']=='LAYER' and v['use']:check(v['layerType'] not in ['SIGNAL','PLANE','POWER'],'INNER_LAYER')
    template=serialize(rows)
    def attr(key):return {v['parentId']:v['value'] for a,v in rows if a['type']=='ATTR' and v['key']==key}
    names=attr('Designator');ids=attr('Footprint');dev=attr('Device')
    nets={};parts={};pos={};locked={}
    for a,v in rows:
        if a['type']=='PAD_NET':
            key=tuple(json.loads(a['id'])[1:])
            check(key not in nets,'DUPLICATE_PAD_NET')
            nets[key]=v['padNet']
    mm=lambda x:round(x*.0254,6)
    for a,v in rows:
        if a['type']!='COMPONENT':continue
        cid=a['id'];k=names[cid];foot=ids[cid];info=devices[dev[cid]]
        check(info['Footprint']==foot and k not in parts and v['layerId']==1 and not v.get('pinSwap'),'COMPONENT '+k)
        pos[k]=[mm(v['x']),mm(v['y']),quarter(v['angle'])]
        if v.get('locked'):locked[k]=pos[k]
        pads={}
        for pid,p in fps[foot]:
            no=str(p['num']);z=p['defaultPad'];t=z['padType'];angle=quarter(p['padAngle'])
            check(no not in pads and not p.get('specialPad') and p['layerId'] in (1,12) and p.get('padType')=='NORMAL','UNSUPPORTED_PAD '+k+'.'+no)
            check(max(abs(p.get(key) or 0) for key in ['padOffsetX','padOffsetY'])<=.02,'PAD_OFFSET')
            th=p['layerId']==12
            if th:check(p['plated'] and p['hole']['holeType']=='ROUND' and p['hole']['width']>0,'UNSUPPORTED_HOLE')
            spec=dict(th=th,net=nets.pop((cid,no,pid)))
            if t in ('RECT','ELLIPSE'):
                w,h=mm(z['width']),mm(z['height'])
                if angle%180:w,h=h,w
                spec.update(rect=[mm(p['centerX']),mm(p['centerY']),w,h])
                if t=='ELLIPSE':spec.update(circle=True)
                else:check(not z.get('radius'),'ROUNDED_PAD')
            elif t=='POLYGON':
                vals=[mm(u) for u in z['path'] if u!='L']
                check(len(vals)%2==0 and not angle and max(abs(p['centerX']),abs(p['centerY']))<.02,'UNSUPPORTED_POLYGON')
                spec['polygon']=list(map(list,zip(vals[::2],vals[1::2])))
            else:raise ValueError('PAD_TYPE '+t)
            pads[no]=spec
        parts[k]=dict(lcsc=info['Supplier Part'],body=policy['body'][k],pads=pads)
        if policy.get('legend'):parts[k]['topPrinting']=printing[foot]
    check(not nets and set(parts)==set(policy['body']),'EXTRA_PIN_OR_BODY')
    for k,v in locked.items():
        check(policy['fixed'].get(k)==v,'LOCKED '+k)
    b={k:policy[k] for k in ['outline','keepouts','fixed','rules','order']}
    for k in ['packing','plane','weights','isolation','banks','spread','candidates','minPadGap','title','rotateRefs','quality','legend','powerCell']:
        if k in policy:b[k]=policy[k]
    if not any(k in b for k in ('packing','banks','candidates','powerCell')):b['candidates']=[{k:v for k,v in pos.items() if k not in b['fixed']}]
    b['nativeAngles']={k:v[2] for k,v in pos.items()}
    b['lockedRefs']=sorted(locked)
    b.update(schema='route-board/1',source='EPRO2_COPY',units='mm',layers=2,parts=parts,
             templateHash=hashlib.sha256(template).hexdigest(),footprintIds={names[k]:v for k,v in ids.items()},
             blockers=['PROCESS_AND_BODY_REVIEW','UNREBUILT_PLANES'])
    if not preparing_outline:check_blank(rows,b)
    return b,template,(uid,i,j)

def footprint_display(data):
    """Restore only missing visibility on footprint palette entries. No graphic edits."""
    lines=data.splitlines(keepends=True)
    footprint=None
    changes=[]
    for i,line in enumerate(lines):
        if line.startswith(b'{"type":"DOCHEAD"'):
            _,doc=next(records(line))
            footprint=doc['uuid'] if doc['docType']=='FOOTPRINT' else None
        elif footprint and line.startswith(b'{"type":"PRIMITIVE"'):
            head,value=next(records(line))
            if isinstance(value,dict) and set(value)=={'color'}:
                key=json.loads(head['id'])
                if key[:1]==['PRIMITIVE'] and len(key)==3 and key[1] in (
                        'DRC','PROHIBITEDREGION','BOARDSHAPE','PARTITION'):
                    changes.append(dict(footprint=footprint,id=head['id'],display=True))
                    lines[i]=serialize([(head,dict(value,display=True))])
    return b''.join(lines),changes

def terminate_snapshot(data):
    """An optional EOF delimiter becomes mandatory when the library is prepended to a page."""
    if data.endswith(b'|\n') or data.endswith(b'|\r\n'):
        return data,0
    end=data.rstrip(b'\r\n')
    tail=end.rsplit(b'\n',1)[-1]
    check(tail.endswith((b'}',b'|')),'INCOMPLETE_LAST_RECORD')
    # Parse the complete pair before appending anything, including for a BLOB.
    list(records(tail))
    suffix=b'\n' if tail.endswith(b'|') else b'|\n'
    out=end+suffix
    return out,len(suffix)

def make(args):
    out=start(args.out)
    policy=load(args.policy)
    source=Path(args.input)
    check(source.stat().st_size<=32*1024**2,'ARCHIVE_TOO_LARGE')
    with zipfile.ZipFile(source) as z:
        names=z.namelist()
        check(len(names)==len(set(names)) and sum(v.file_size for v in z.infolist())<=96*1024**2,'ZIP_LIMIT')
        check(shutil.disk_usage(out).free>sum(v.file_size for v in z.infolist())+32*1024**2,'DISK_SPACE_LOW')
        keys=[v for v in names if v.lower().endswith('.epru')]
        check(len(keys)==1 and 'project2.json' in names,'EXPECTED_EPRO2')
        key=keys[0];data=z.read(key)
        b,template,(uid,i,j)=extract(data,policy)
        b['sourcePlanHash']=reconcile(b,load(args.plan),load(args.intent))
        if getattr(args,'baseline',None) or getattr(args,'independent',False):
            from screen import regressions,required_pairs
            check(not getattr(args,'independent',False) or (args.baseline and not b.get('powerCell')),'INDEPENDENT_REQUIRES_BASELINE_AND_GENERIC')
            old=load(args.baseline)
            flags=regressions(old,b)+required_pairs(b)
            # Enforce current requirements on the candidate. Older baselines may lack newly added checks.
            save(out/'constraints.json',dict(baseline=digest(old),issues=flags,independent=bool(getattr(args,'independent',False))))
            check(not flags,'BASELINE '+str(flags[:4]))
        save(out/'board.json',b);(out/'blank.epcb2').write_bytes(template)
        args.template=out/'blank.epcb2';args.board=out/'board.json';args.out=out/'evidence';args.cmd='route'
        result=run(args)
        state=load(args.out/'state.json')
        check(state['stages']['cli_format']['status']=='PASS','CLI_FORMAT_REQUIRED')
        new=(args.out/'routed.epcb2').read_bytes()
        combined,defaults=footprint_display(data[:i]+new+data[j:])
        combined,result['endDelimiterBytes']=terminate_snapshot(combined)
        result['footprintDisplayDefaults']=defaults
        full=out/'combined.epru'
        full.write_bytes(combined)
        validation=verify_file(full);save(out/'document-check.json',validation)
        check(validation['status']=='PASS','PROJECT_FORMAT_CHECK_FAILED see document-check.json')
        result['documentCheck']=validation['summary']
        title=('GPT-TPS-RC30' if b.get('powerCell') else 'PCB-RC30.2-DRAFT');path=out/(title+'.epro2')
        with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED) as dst:
            for name in names:
                if name==key:dst.writestr(title+'.epru',combined)
                elif name=='project2.json':
                    obj=json.loads(z.read(name));obj.update(title=title,description='Routing draft. Rebuild copper and run DRC.')
                    dst.writestr(name,json.dumps(obj,ensure_ascii=False))
                elif name!='IMAGE/'+uid+'.webp':dst.writestr(name,z.read(name))
    with zipfile.ZipFile(path) as checkzip:
        check(not checkzip.testzip() and checkzip.read(title+'.epru')==combined,'ZIP_MISMATCH')
    result.update(inputSHA256=hashlib.sha256(source.read_bytes()).hexdigest(),outputSHA256=hashlib.sha256(path.read_bytes()).hexdigest(),project=path.name,policyHash=digest(policy))
    save(out/'project-report.json',result)
    return result

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ['input','policy','plan','intent','out']:parser.add_argument('--'+key,required=True)
    parser.add_argument('--baseline')
    parser.add_argument('--independent',action='store_true')
    parser.add_argument('--attempts',type=int,default=1,choices=[1,2,3,4])
    try:print(json.dumps(make(parser.parse_args()),ensure_ascii=False))
    except Exception as err:
        print(json.dumps(dict(status='BLOCKED',reason=str(err)[:480],release='BLOCKED'),ensure_ascii=False))
        sys.exit(2)
