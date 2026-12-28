"""Only reads the selected editor PCB. Does not switch documents, recalculate pours or save."""
import argparse,subprocess,tempfile,shutil,sys
from pcb import start,run
from core import *

JS="""
async function identity(){
  let a=await eda.dmt_SelectControl.getCurrentDocumentInfo(),p=await eda.dmt_Project.getCurrentProjectInfo(),b=await eda.dmt_Pcb.getCurrentPcbInfo();
  if(!a||!b||p.uuid!==expected.project||a.parentProjectUuid!==p.uuid||a.uuid!==expected.pcb||b.uuid!==expected.pcb)throw Error('WRONG_ACTIVE_PCB');
}
await identity();
let C=eda.pcb_PrimitiveComponent,D=eda.pcb_Document;
const rows=(a,k)=>a.map(b=>k.split(' ').map(n=>b['getState_'+n]()));
let parts=[];
for(const c of await C.getAll()){
 let pins=await C.getAllPinsByPrimitiveId(c.getState_PrimitiveId());
 parts.push({ref:c.getState_Designator(),x:c.getState_X(),y:c.getState_Y(),a:c.getState_Rotation(),layer:c.getState_Layer(),
 footprint:c.getState_Footprint().name,pins:rows(pins,'PadNumber Net X Y')});
}
let lines=rows(await eda.pcb_PrimitiveLine.getAll(),'Net Layer StartX StartY EndX EndY LineWidth');
let vias=rows(await eda.pcb_PrimitiveVia.getAll(),'Net X Y HoleDiameter Diameter');
let pours=await eda.pcb_PrimitivePour.getAll(),planes=rows(pours,'Net Layer'),fills=[];
if(pours.length){
 let regions=await eda.pcb_PrimitivePoured.getAll();
 for(const c of pours){
  let count=0;
  for(const f of regions)if(f.getState_PourPrimitiveId()===c.getState_PrimitiveId()){
    let arr=f.getState_PourFills();
    if(Array.isArray(arr))count+=arr.filter(g=>g&&g.path&&Array.isArray(g.path.complexPolygon)&&g.path.complexPolygon.some(a=>a.length>=6)).length;
  }
  fills.push([c.getState_Net(),c.getState_Layer(),count]);
 }
}
let planePaths=pours.map(c=>[c.getState_Net(),c.getState_Layer(),c.getState_ComplexPolygon().getSource()]);
let outline=(await eda.pcb_PrimitivePolyline.getAll()).filter(p=>p.getState_Layer()===11).map(p=>p.getState_Polygon().getSource());
let drc=await eda.pcb_Drc.check(true,false,true),rat=await D.getRatlines(),ratState=await D.getCalculatingRatlineStatus();
await identity();
return {parts,lines,vias,planes,fills,planePaths,outline,drc,rat,ratState,expected};
"""

def capture(session,project,pcb):
    exe=shutil.which('lceda-pro')
    check(exe and session and project and pcb,'CLI_OR_ID_MISSING')
    with tempfile.TemporaryDirectory() as folder:
        f=Path(folder)/'read.js';wanted=dict(project=project,pcb=pcb)
        f.write_text('const expected='+json.dumps(wanted)+';'+JS,encoding='utf8')
        r=subprocess.run([exe,'invoke','--session',session,'--timeout','45000','--code-file',str(f)],capture_output=True,timeout=55)
        a=json.loads(r.stdout)
        check(a.get('ok') is True and a['value']['expected']==wanted,'LIVE_READ '+str(a.get('error'))[:160])
        return a['value']

def compare(b,d,s):
    mm=lambda v:v*.0254
    issues=[];actual={}
    def expect(ok,why):
        if not ok:issues.append(why)
    pads=copper(b,d['placement']);seen=set()
    for c in s['parts']:
        k=c['ref']
        if k not in b['parts'] or k in seen:issues.append('EXTRA '+k);continue
        seen.add(k);x,y,a=d['placement'][k]
        expect(c['layer']==1 and math.dist([x,y],[mm(c['x']),mm(c['y'])])<.005 and abs((c['a']-a+180)%360-180)<.01,'POSE '+k)
        if b['parts'][k].get('footprint'):expect(c.get('footprint')==b['parts'][k]['footprint'],'FOOTPRINT '+k)
        for no,n,u,v in c['pins']:
            key=k+'.'+str(no);expect(key not in actual,'DUPLICATE '+key);actual[key]=n or ''
            expect(key in pads and pads[key][2].buffer(.005).covers(Point(mm(u),mm(v))),'PAD '+key)
    expect(seen==set(b['parts']),'MISSING_PARTS')
    expect(actual=={k+'.'+no:p['net'] for k,c in b['parts'].items() for no,p in c['pads'].items()},'NETLIST')
    # The native editor can split a segment into many shorter segments.
    def traces(lines):
        groups=defaultdict(list)
        for n,l,x,y,u,v,w in lines:groups[n,l,round(w,2)].append(LineString([(x,y),(u,v)]))
        return {key:sh.union_all(ls) for key,ls in groups.items()}
    p=traces(d['tracks']);q=traces([[n,l,*map(mm,a)] for n,l,*a in s['lines']])
    expect(set(p)==set(q),'NET_LAYER_WIDTH')
    for k in p.keys()&q.keys():
        expect(p[k].buffer(.004).covers(q[k]) and q[k].buffer(.004).covers(p[k]),'LINE '+str(k))
    vs=[[n,*map(mm,a)] for n,*a in s['vias']]
    for n,*a in d['vias']:
        idx=next((i for i,(m,*z) in enumerate(vs) if n==m and max(abs(u-v) for u,v in zip(a,z))<.004),None)
        if idx is None:issues.append('VIA '+n)
        else:vs.pop(idx)
    expect(not vs,'EXTRA_VIA')
    if b.get('plane'):expect(sorted(s['planes'])==[[b['plane'],1],[b['plane'],2]],'POUR_BOUNDARY')
    if b.get('plane'):
        fills=s.get('fills') or []
        expect(len(fills)==2 and sorted([[net,layer] for net,layer,count in fills if type(count)==int and count>0])==[[b['plane'],1],[b['plane'],2]],'POUR_FILL_EMPTY')
    x,y,w,h,r=b['outline'];ol=s['outline']
    expect(len(ol)==1 and len(ol[0])==7 and ol[0][0]=='R' and all(abs(mm(i)-j)<.004 for i,j in zip(ol[0][1:],[x,y+h,w,h,0,r])),'OUTLINE')
    if b.get('plane'):
        e=b['rules']['edge']
        target=[x+e,y+h-e,w-2*e,h-2*e,0,max(0,r-e)]
        def match(poly):
            while isinstance(poly,list) and len(poly)==1:poly=poly[0]
            return isinstance(poly,list) and len(poly)==7 and poly[0]=='R' and all(isinstance(i,(int,float)) and abs(mm(i)-j)<.004 for i,j in zip(poly[1:],target))
        paths=s.get('planePaths',[])
        expect(len(paths)==2 and sorted([[n,l] for n,l,poly in paths if match(poly)])==[[b['plane'],1],[b['plane'],2]],'POUR_PATH_MISSING_OR_CHANGED')
    expect(s['drc']==[],'DRC')
    expect(s['ratState']=='active' and s['rat'].get('total')==0 and s['rat'].get('items')==[] and s['rat'].get('hasMore') is False,'RATLINES')
    return dict(status='READBACK_MATCH' if not issues else 'BLOCKED',issues=issues,release='BLOCKED',unverified=['POUR_GEOMETRY_AND_RETURN_PATH','MECHANICAL','SILK','ELECTRICAL','FAB'])

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['session','project','pcb','run','out']:parser.add_argument('--'+name,required=True)
    a=parser.parse_args();a.cmd='audit';check(run(a)['status']=='AUDIT_OK','OFFLINE_AUDIT')
    out=start(a.out);path=Path(a.run)
    b=load(path/'board.json');d=load(path/'route.json')
    s=capture(a.session,a.project,a.pcb);save(out/'live.json',s)
    r=compare(b,d,s);r.update(routeHash=digest(d),liveHash=digest(s))
    save(out/'review.json',r);print(json.dumps(r,ensure_ascii=False))
    return 0 if r['status']=='READBACK_MATCH' else 2

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:
        print(json.dumps(dict(status='BLOCKED',reason=str(e)[:180]),ensure_ascii=False));sys.exit(2)
