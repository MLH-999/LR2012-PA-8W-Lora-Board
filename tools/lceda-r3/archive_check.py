"""Fail closed for single-board, single-page EPRO2 tree wiring. No editor write or import."""
import os,sys,json,zipfile,hashlib,argparse
from pathlib import Path
from collections import Counter,defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent/'lceda-schematic/canonical'))
from lib import plancheck,offline,neat
def must(ok,why):
    if not ok:raise ValueError(why)

def unique(rows):
    d=dict(rows)
    must(len(d)==len(rows),'DUPLICATE_JSON_KEY')
    return d

def documents(path):
    must(Path(path).stat().st_size<32*1024**2,'ARCHIVE_TOO_LARGE')
    with zipfile.ZipFile(path) as z:
        files=z.namelist()
        sources=[k for k in files if k.lower().endswith('.epru')]
        must(len(files)==len(set(files)) and 'project2.json' in files and len(sources)==1 and sum(f.file_size for f in z.infolist())<=96*1024**2,'INVALID_PROJECT_ZIP')
        data=z.read(sources[0])
    docs=defaultdict(list)
    rows=None
    lines=data.decode('utf-8-sig').splitlines()
    for i,row in enumerate(lines):
        if row.endswith('|'):row=row[:-1]
        else:must(i==len(lines)-1 and row.rstrip().endswith('}'),'RECORD_DELIMITER')
        head,body=row.split('||',1)
        h=json.loads(head,object_pairs_hook=unique)
        v=json.loads(body,object_pairs_hook=unique) if body else None
        if h['type']=='DOCHEAD':
            rows=[];docs[v['docType']].append((v['uuid'],rows))
        must(rows is not None,'DOCHEAD_REQUIRED')
        if v is not None:rows.append((h.get('id'),h['type'],v))
    return docs

def verify(path,p):
    must(plancheck.plan_hash(p)==p['meta']['planHash'],'STALE_PLAN')
    must(p.get('wires') and not p.get('flags') and offline.simulate(p)==(p['targetNetlist'],[],[]),'EXPECTED_COMPLETE_TREE_PLAN')
    docs=documents(path)
    def one(key):
        must(len(docs[key])==1,'EXPECTED_ONE_'+key+' found '+str(len(docs[key])))
        return docs[key][0]
    uid,sch=one('SCH_PAGE')
    must(uid==p['pageUuid'],'STALE_PAGE_UUID')
    def meta(rows):
        items=[v for k,t,v in rows if t=='META']
        must(len(items)==1,'META_REQUIRED')
        return items[0]
    def attrs(rows,key):
        return unique([(v['parentId'],v['value']) for k,t,v in rows if t=='ATTR' and v.get('key')==key])
    def get(rows,kind):return unique([(k,v) for k,t,v in rows if t==kind])
    lines=get(sch,'LINE');wires=get(sch,'WIRE');nets=attrs(sch,'NET')
    must(wires and lines,'EMPTY_SCHEMATIC_WIRES')
    must(set(nets)==set(wires) and all(nets.values()),'WIRE_NET_MISMATCH')
    seen=set()
    def segment(net,x,y,u,v):
        return net,tuple(sorted([(round(x,5),round(y,5)),(round(u,5),round(v,5))]))
    actual=Counter()
    for v in lines.values():
        wire=v['lineGroup'];seen.add(wire)
        actual[segment(nets[wire],v['startX'],-v['startY'],v['endX'],-v['endY'])]+=1
    expected=Counter(segment(n,*a,*b) for n,a,b in neat.segments(p['wires']))
    must(seen==set(wires) and actual==expected,'SCH_LINE_OR_NET_DIFF')
    sid,s=one('SCH');bid,_=one('BOARD');pid,pcb=one('PCB')
    must(meta(sch)['schematic']==sid and meta(pcb)['board']==bid==meta(s)['board'],'BOARD_LINK')
    refs=attrs(sch,'Designator');parts=get(sch,'COMPONENT')
    pcbRefs=attrs(pcb,'Designator');placements=get(pcb,'COMPONENT')
    must(set(pcbRefs)==set(placements) and len(refs)==len(pcbRefs)==len(p['parts']) and set(refs.values())==set(pcbRefs.values())=={x['ref'] for x in p['parts']},'REF_SET')
    ids=attrs(sch,'Unique ID');devices=attrs(sch,'Device');other=attrs(pcb,'Device')
    schparts={x['ref']:x for x in p['parts']}
    for k,r in refs.items():
        a=parts[k];b=schparts[r]
        must(abs(a['x']-b['x'])<.0001 and abs(a['y']+b['y'])<.0001 and (a['rotation']-b['rot'])%360==0,'POSE '+r)
    link={r:(ids[k],devices[k]) for k,r in refs.items()}
    must(len(set(x[0] for x in link.values()))==len(link) and all(all(x) for x in link.values()) and link=={r:(placements[k]['attrs']['Unique ID'],other[k]) for k,r in pcbRefs.items()},'DEVICE_OR_UNIQUE_ID_DIFF')
    pins=[]
    for k,v in get(pcb,'PAD_NET').items():
        _,parent,pin,*_=json.loads(k)
        pins.append((pcbRefs[parent]+'.'+str(pin),v['padNet'] or ''))
    must(unique(pins)==p['targetNetlist'],'PCB_NET_DIFF')
    return dict(status='ARCHIVE_MATCH',sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(),planHash=p['meta']['planHash'],
                parts=len(refs),pins=len(pins),wireGroups=len(wires),lines=len(lines),board=bid,pcb=pid,page=uid,release='BLOCKED')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--file',required=True);ap.add_argument('--plan',required=True)
    a=ap.parse_args()
    try:print(json.dumps(verify(a.file,json.loads(Path(a.plan).read_text(encoding='utf-8-sig'),object_pairs_hook=unique))))
    except Exception as e:
        print(json.dumps(dict(status='BLOCKED',reason=str(e)[:230])));sys.exit(2)
