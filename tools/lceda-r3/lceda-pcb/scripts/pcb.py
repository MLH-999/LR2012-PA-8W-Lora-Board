"""LCEDA offline planning entry point."""
import sys,shutil,argparse,traceback
from router import *
from finish import budgets,legend,verify_legend,preview
from inputs import reconcile,from_dsf
from view import draw
from native import generate,readback,verify_file

EX=Path(__file__).resolve().parents[1]/'examples'

def start(path):
    d=Path(path);d.mkdir(exist_ok=True,parents=True)
    check(not any(d.iterdir()),'OUTPUT_NOT_EMPTY')
    check(shutil.disk_usage(d).free>=20*1024**2,'DISK_SPACE_LOW')
    return d

def run(args):
    if args.cmd=='audit':
        d=Path(args.run);state=load(d/'state.json')
        check(state.get('status')=='OFFLINE_OK' and {'board.json','route.json','trials.json','preview.svg','geometry.json'}<=state['files'].keys(),'RUN_INCOMPLETE')
        if state['stages']['native_source']['status']=='PASS':check('routed.epcb2' in state['files'],'NO_NATIVE')
        for name,h in state['files'].items():
            check(Path(name).name==name and hashlib.sha256((d/name).read_bytes()).hexdigest()==h,'STALE '+name)
        b=load(d/'board.json');result=load(d/'route.json')
        check(result['inputHash']==digest(b)==state['inputHash'],'INPUT_CHANGED')
        if (d/'routed.epcb2').exists():
            check(readback((d/'routed.epcb2').read_bytes())=={k:result[k] for k in ['placement','tracks','vias']},'NATIVE_MISMATCH')
        m=audit(b,result)
        if b.get('quality'):
            q=budgets(b,result,m)
            check(q['status']=='PASS' and load(d/'quality.json')==q,'QUALITY_AUDIT')
        if b.get('legend'):
            labels=legend(b,result)
            check(labels==load(d/'legend.json'),'LEGEND_AUDIT')
            if (d/'routed.epcb2').exists():verify_legend(b,result,(d/'routed.epcb2').read_bytes())
        return dict(status='AUDIT_OK' if m['status']=='PASS' else 'BLOCKED',metrics=m,release='BLOCKED')
    out=start(args.out)
    stages={};files={};state=dict(schema='pcb-run/1',status='BLOCKED',stages=stages,files=files,release='BLOCKED')
    def mark(name,status,**kw):
        stages[name]=dict(status=status,**kw);save(out/'state.json',state)
    def store(name,content):
        raw=content if isinstance(content,bytes) else content.encode('utf8') if isinstance(content,str) else json.dumps(content,indent=1,ensure_ascii=False,allow_nan=False).encode('utf8')
        (out/name).write_bytes(raw);files[name]=hashlib.sha256(raw).hexdigest()
    phase='inputs'
    try:
        if args.cmd=='demo':
            if args.case=='power':
                args.board=EX/'tps63020.json';args.plan=EX/'schematic.json';args.intent=EX/'intent.json'
                args.template=EX/'blank.epcb2'
            else:args.board=EX/'tps62933-sandbox.json'
        if args.cmd=='dsf':
            b=from_dsf(load(args.snapshot),load(args.candidates),load(args.policy))
        else:b=load(args.board)
        state['inputHash']=digest(b)
        store('board.json',b)
        check(bool(args.plan)==bool(args.intent),'PAIR_PLAN_INTENT')
        if args.plan:
            plan,intent=load(args.plan),load(args.intent)
            h=reconcile(b,plan,intent)
            check(b.get('sourcePlanHash',h)==h,'BOARD_PLAN_HASH')
            store('source-plan.json',plan);store('intent.json',intent)
            state['sourcePlanHash']=h
        mark('inputs','PASS',board=digest(b))
        state['blockers']=b.get('blockers',[])+([] if args.plan else ['PLAN_NOT_LINKED'])+['LIVE_READBACK','POUR_AND_SILK','THERMAL_CURRENT_MECHANICAL','FAB_REVIEW']
        phase='layout_route'
        chosen,records=compete(b,args.attempts)
        store('trials.json',records)
        from grouping import stats,metrics
        store('counts.json',stats(records))
        check(chosen is not None,'NO_COMPLETE_ROUTE '+str([(v['candidate'],v.get('reason') or v.get('errors',[])[:1]) for v in records[:4]]))
        chosen['inputHash']=digest(b)
        mark(phase,'PASS',choice=chosen['choice'],trials=len(records))
        phase='copper_audit';m=audit(b,chosen);check(m['status']=='PASS','COPPER_CHECK')
        store('route.json',chosen);store('geometry.json',m);store('preview.svg',draw(b,chosen,m))
        store('layers.json',metrics(b,chosen))
        mark(phase,'PASS',pads=m['pads'],segments=m['tracks'],vias=m['vias'])
        if b.get('quality'):
            phase='quality'
            q=budgets(b,chosen,m);store('quality.json',q)
            check(q['status']=='PASS','QUALITY');mark(phase,'PASS')
        if b.get('legend'):
            phase='legend'
            labels=legend(b,chosen);store('legend.json',labels)
            store('top.svg',preview(b,chosen,labels))
            store('bottom.svg',preview(b,chosen,[],2,False))
            mark(phase,'PASS',labels=len(labels),scope='ESTIMATE')
        phase='native_source'
        if args.template:
            check(args.plan and not b.get('source')=='DSF_SIMULATION','FROZEN_PLAN_REQUIRED')
            raw=generate(b,chosen,Path(args.template).read_bytes())
            store('routed.epcb2',raw)
            if b.get('legend'):verify_legend(b,chosen,(out/'routed.epcb2').read_bytes())
            rb=readback((out/'routed.epcb2').read_bytes())
            check(rb=={k:chosen[k] for k in rb} and audit(b,rb)['status']=='PASS','NATIVE_MISMATCH')
            mark(phase,'PASS',readback='FILE_ONLY')
            phase='cli_format';result=verify_file(out/'routed.epcb2')
            mark(phase,**result)
            check(result['status'] in ('PASS','BLOCKED'),'CLI_SCHEMA '+str(result.get('issues',result))[:180])
        else:mark(phase,'BLOCKED',reason='NO_REVIEWED_TEMPLATE')
        for stage in ['live_readback','full_drc','manufacture','bench']:mark(stage,'BLOCKED')
        state['status']='OFFLINE_OK'
        save(out/'state.json',state)
        return dict(status=state['status'],release='BLOCKED',choice=chosen['choice'],trials=len(records),metrics=m,blockers=state['blockers'],out=str(out))
    except Exception as e:
        mark(phase,'FAIL',error=str(e)[:440]);raise

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    cmds=parser.add_subparsers(dest='cmd',required=True)
    for name in ['demo','route','dsf','audit']:
        cmd=cmds.add_parser(name)
        if name=='audit':cmd.add_argument('--run',required=True);continue
        cmd.add_argument('--out',required=True)
        cmd.add_argument('--attempts',type=int,choices=[1,2,3,4],default=1)
        if name=='demo':cmd.add_argument('--case',choices=['power','sandbox'],default='power')
        if name=='route':cmd.add_argument('--board',required=True)
        if name=='dsf':
            for k in ['snapshot','candidates','policy']:cmd.add_argument('--'+k,required=True)
        for k in ['plan','intent','template']:
            if name=='route':cmd.add_argument('--'+k)
            else:cmd.set_defaults(**{k:None})
    try:
        r=run(parser.parse_args());print(json.dumps(r,ensure_ascii=False))
        return 0 if r['metrics']['status']=='PASS' else 2
    except Exception as e:
        print(json.dumps(dict(status='BLOCKED',reason=str(e)[:460],release='BLOCKED'),ensure_ascii=False))
        return 2
if __name__=='__main__':sys.exit(main())
