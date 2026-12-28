"""Offline drafting commands. Real editor writes are only performed by run_eda.py."""
import argparse,json,sys,re
from pathlib import Path
from lib import fit_rows as fit,composition,neat,plancheck,layout_compact
from lib.draft_svg import svg
from lib.design_review import review

ROOT=Path(__file__).resolve().parent.parent
SAMPLE=ROOT/'examples/gpt-tps'


def unique(pairs):
    obj={}
    for k,v in pairs:
        if k in obj:raise ValueError('DUPLICATE_KEY '+k)
        obj[k]=v
    return obj


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'),object_pairs_hook=unique)


def write(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')


def page(e,r):
    if 'planFieldsProduced' not in e:
        if e.get('frameEvidence',{}).get('evidenceLevel')!='TEST_FIXTURE':
            raise ValueError('Use complete frame_tool inspect evidence')
        return e
    identity=e['identity'];p=e['planFieldsProduced']
    if not p or not e.get('verifiedOnRealPage') or not p.get('frameVerified'):
        raise ValueError('FRAME_NOT_VERIFIED')
    f=dict(p,projectUuid=identity['projectUuid'],pageUuid=identity['pageUuid'],pageName=identity['pageName'],
           boardName=r.get('boardName',r['board']),schematicName=r['schematicName'])
    for k in ['projectUuid','pageUuid']:
        if r.get(k,f[k])!=f[k]:raise ValueError('FRAME_MISMATCH '+k)
    for k in ['measurement','evidenceLevel','verifiedOnRealPage','source']:
        if k in e:f['frameEvidence'][k]=e[k]
    return f


def choose_layout(plan, recipe, args):
    """Sweep pitches. Fit empty lanes only on request or when every pitch exceeds the frame."""
    buses=recipe.get('globalNets',[])
    if not isinstance(buses,list) or any(not isinstance(n,str) or not n for n in buses):
        raise ValueError('BAD_GLOBAL_NETS')
    if args.max_crossings is not None and args.max_crossings<0:raise ValueError('BAD_CROSSING_LIMIT')
    if args.tune and not recipe.get('rows'):raise ValueError('TUNE_REQUIRES_ROWS')
    pitch=recipe.get('pitch',[90,100]) if recipe.get('rows') else None
    pitches=[pitch]
    force_fit=getattr(args,'fit',False)
    if force_fit and not recipe.get('rows'):raise ValueError('FIT_REQUIRES_ROWS')
    if args.tune and not force_fit and 'axes' not in recipe:
        x,y=pitch
        for dx,dy in [(0,10),(10,0),(15,15),(-10,-10)]:
            if min(x+dx,y+dy)>=20:pitches.append([x+dx,y+dy])
    all_trials=[];winner=None;winner_key=None;issues=[]
    def options():
        if not force_fit:
            for spacing in pitches:
                yield spacing,plan if spacing==pitch else composition.arrange(plan,dict(recipe,pitch=spacing)),{}
        # Only compact automatically when every regular spacing missed the frame.
        if force_fit or (args.tune and 'axes' not in recipe and len(all_trials)==len(pitches)
                         and all(t.get('error')=='LAYOUT_OUTSIDE_FRAME' for t in all_trials)):
            try:
                q=fit.fit(plan,recipe)
            except ValueError as exc:
                if not str(exc).startswith('FIT_CAPACITY'):raise
                all_trials.append(dict(index=len(all_trials),error='FIT_CAPACITY',reason=str(exc)))
                return
            yield pitch,composition.arrange(plan,q),dict(rows=q['rows'],axes=q['axes'])
    for spacing,trial,fitted in options():
        hits=fit.violations(trial)
        if hits:
            all_trials.append(dict(index=len(all_trials),pitch=spacing,error='LAYOUT_OUTSIDE_FRAME',
                                   reason=hits[0],violations=hits,fitted=bool(fitted)))
            continue
        result,report=neat.best(trial,buses,args.attempts,args.max_crossings,recipe.get('railGroups'))
        if fitted:report['fitted']=fitted
        offset=len(all_trials)
        for item in report['trials']:
            item.update(index=len(all_trials),pitch=spacing,fitted=bool(fitted))
            all_trials.append(item)
        if report.get('issues'):issues.extend(report['issues'])
        if result:
            index=offset+report['selected']
            key=(all_trials[index]['cost'],index)
            if winner_key is None or key<winner_key:
                winner_key=key
                winner=(result,dict(report,selected=index,pitch=spacing,trials=all_trials))
                if getattr(args,'fast',False) and not report['metrics']['crossings'] and not report['metrics']['shortSegments']:
                    winner[1]['earlyStop']='NO_CROSSING_OR_SHORT_SEGMENT'
                    break
    if winner:return winner
    report=dict(status='BLOCKED',trials=all_trials)
    if issues:report['issues']=issues[:4]
    return None,report


def run(a):
    if a.action=='check':
        if a.plan:
            if a.inspect:raise ValueError('USE_INSPECT_WITH_RECIPE')
            p=read(a.plan)
            if p.get('meta',{}).get('planHash')!=plancheck.plan_hash(p):raise ValueError('INPUT_HASH_MISMATCH')
        else:
            if not a.inspect:raise ValueError('INSPECT_REQUIRED')
            r=read(a.recipe)
            if not r.get('parts'):raise ValueError('EMPTY_PARTS')
            # Only the symbol and net data matter here. No layout or real page needed.
            r=dict(r,rows=[' '.join(r['parts'])],pitch=[90,100])
            r.pop('axes',None)
            p=composition.expand(r,read(a.inspect),read(SAMPLE/'frame.json'))
        if not p.get('parts') or not p.get('targetNetlist'):raise ValueError('EMPTY_DESIGN')
        design=review(p)
        return dict(status=design['status'],designReview=design,netWarnings=plancheck.netname_issues(p))
    if a.action=='audit':
        p=read(a.plan)
        issues,stats=plancheck.validate_plan(p)
        if issues:return dict(status='BLOCKED',issues=issues[:6],count=len(issues))
        return dict(status='OFFLINE_OK',metrics=neat.metrics(p),designReview=review(p),unverified=stats['elecUnverified'],blocked=p.get('blocked',[]))
    dest=Path(a.out)
    dest.mkdir(parents=True,exist_ok=True)
    if any(dest.iterdir()):raise ValueError('OUTPUT_NOT_EMPTY: choose another directory')
    if a.action=='demo':
        a.recipe=SAMPLE/'recipe.json';a.inspect=SAMPLE/'inspect.json';a.frame=SAMPLE/'frame.json'
    if a.action=='route':
        p=read(a.plan)
        if p.get('meta',{}).get('planHash')!=plancheck.plan_hash(p):raise ValueError('INPUT_HASH_MISMATCH')
        if p.get('wires') or p.get('flags'):raise ValueError('EXISTING_DRAWING: use audit')
        r=read(a.grid) if a.grid else {}
        if a.grid and 'rows' not in r:raise ValueError('GRID_REQUIRES_ROWS')
        if 'rows' in r:p=composition.arrange(p,r)
    else:
        r=read(a.recipe)
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*',r['board']): raise ValueError('BAD_BOARD_ID')
        if a.action=='parts':
            write(dest/'parts.json',[dict(ref=ref,lcsc=c['lcsc'],x=0,y=0,rot=0) for ref,c in r['parts'].items()])
            return dict(status='PARTS_READY',file=str(dest/'parts.json'))
        p=composition.expand(r,read(a.inspect),page(read(a.frame),r))
    result,report=choose_layout(p,r,a)
    report['designReview']=review(p)
    if result:
        real=result.get('frameEvidence',{}).get('verifiedOnRealPage') is True
        issues,stats=plancheck.validate_plan(result,strict_frame=real)
        report.update(frame='MEASURED' if real else 'FIXTURE',blocked=result.get('blocked',[]),
                      unverified=stats.get('elecUnverified'),netWarnings=stats.get('netnameWarningDetail'))
        if issues:
            report.update(status='BLOCKED',issues=issues[:5])
        else:
            (dest/'preview.svg').write_text(svg(result),encoding='utf8')
            write(dest/'plan.json',result)
            if a.tune or report.get('fitted'):
                write(dest/'selected-input.json',dict(r,pitch=report['pitch'],**report.get('fitted',{})))
    write(dest/'report.json',report)
    brief={k:v for k,v in report.items() if k!='trials'}
    if not result:
        brief['errors']=[]
        for trial in report['trials']:
            if 'error' not in trial:continue
            err={k:trial[k] for k in ('error','pin','reason') if trial.get(k) is not None}
            diag=trial.get('diagnostics')
            if diag:err.update(net=trial.get('net'),blockers=diag['counts'],example=next(iter(diag['candidates']),None))
            if err not in brief['errors']:brief['errors'].append(err)
        brief['errors']=sorted(brief['errors'],key=lambda e:(e['error']!='CROSSING_BUDGET',
                                (e.get('reason') or {}).get('actual',0) if e['error']=='CROSSING_BUDGET' else 0))[:4]
    brief['directory']=str(dest)
    return brief


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    cmd=sub.add_parser('check',help='check design topology before routing (exit 2 on unresolved findings)')
    source=cmd.add_mutually_exclusive_group(required=True)
    source.add_argument('--plan')
    source.add_argument('--recipe')
    cmd.add_argument('--inspect')
    for name in ['demo','parts','draw','route','audit']:
        cmd=sub.add_parser(name)
        if name!='audit':cmd.add_argument('--out',required=True)
        if name in ('parts','draw'):cmd.add_argument('--recipe',required=True)
        if name in ('route','audit'):cmd.add_argument('--plan',required=True)
        if name=='route':cmd.add_argument('--grid')
        if name=='draw':
            cmd.add_argument('--inspect',required=True);cmd.add_argument('--frame',required=True)
        if name in ('demo','route','draw'):
            cmd.add_argument('--attempts',type=int,choices=range(1,7),default=4)
            cmd.add_argument('--max-crossings',type=int)
            cmd.add_argument('--fit',action='store_true',help='compact empty lanes and size rows/columns from measured geometry')
            cmd.add_argument('--fast',action='store_true',help='stop pitch sweep after a clean feasible pitch')
            cmd.add_argument('--tune',action='store_true',help='compare up to five grid spacings without changing cells or nets')
    try: out=run(parser.parse_args())
    except (ValueError,KeyError,TypeError,IndexError,AttributeError,OSError,ArithmeticError) as exc:
        out={'status':'BLOCKED','reason':str(exc)[:360]}
    print(json.dumps(out,ensure_ascii=False))
    return 2 if out['status']=='BLOCKED' else 0


if __name__=='__main__':sys.exit(main())
