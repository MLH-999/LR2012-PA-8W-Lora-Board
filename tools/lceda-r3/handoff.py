"""RC30 handoff. Offline demo or handoff from the real schematic gate. Never writes to an editor."""
import sys,os,shutil,subprocess,json,argparse
from pathlib import Path
base=Path(__file__).resolve().parent
sch=base/'lceda-schematic'/'canonical'
pcb=base/'lceda-pcb'
sys.path.insert(0,str(sch))
from lib import plancheck,design_review
from clean import read,write

def require(ok,description):
    if not ok: raise ValueError(description)
def pin_baseline(out,baseline):
    """Bind successive layout folders of one independent job to the same reviewed input."""
    import hashlib
    pin=out.parent/'rc302-baseline.sha256'
    h=hashlib.sha256(baseline.read_bytes()).hexdigest()
    try:
        with pin.open('x',encoding='ascii') as f:f.write(h+'\n')
    except FileExistsError:
        require(pin.read_text(encoding='ascii').strip()==h,'BASELINE_CHANGED in this job. Compare the first reviewed board and preserve its constraints.')
    return h
def permit_status(gate,states,allow_style=False):
    require(len(set(states))==1,'Inconsistent status')
    classification=gate['drcClassification']; warnings=gate['warnings']
    require(not any(classification[k] for k in ('fatal','unknown','intermediate_expected')),'Unresolved DRC')
    require(warnings==classification['warning'],'Inconsistent warnings')
    if states[0]=='COMPLETE':
        require(not warnings,'Unexpected warnings')
        return []
    require(allow_style and states[0]=='COMPLETE_WITH_WARNINGS' and warnings and all(x.get('rule')=='ATTRMATCHCODE' and x.get('prims') for x in warnings),'Review warnings; only --allow-attr-style with ATTRMATCHCODE alone is supported')
    require(not any(gate[k] for k in ('selection_blocked','electricalUnverified','textCollisionWarnings','textOverlapWarnings')),'Additional issues')
    checks=gate['checks']
    require(checks and all(x['ok'] is True for x in checks) and {'netlist_diff_zero','drc_zero','attrs_name_eq_value_hidden_value_shown','geometry_clearance_pass','electrical_review_pass'}<={x['name'] for x in checks},'Incomplete gate checks')
    return warnings

def check_live(plan,run,allow_style=False):
    p=read(plan)
    h=plancheck.plan_hash(p)
    require(p['meta']['planHash']==h,'Plan hash mismatch')
    issues,stats=plancheck.validate_plan(p,strict_frame=True)
    require(not issues and not p.get('blocked') and not stats.get('elecUnverified'),'Plan invalid, blocked or unverified '+str(issues[:2]))
    design=design_review.review(p)
    require(not design['blockedIds'],'ELEC_INCOMPLETE '+str(design['blockedIds']))
    summary=read(run/'gate_summary.json')
    b=p['board']
    require(Path(b).name==b and b not in ('','.','..'),'Invalid board')
    board=run/b
    gate=read(board/'gate.json')
    result=read(board/'result.json')
    entry=summary['gates'][b]
    require(summary['evidence']==result['evidence']=='real-eda','Real schematic evidence required')
    require(all(g.get('planHash')==h for g in (entry,gate,result)),'Run does not match plan')
    require(gate['drawing_gate_pass'] and entry['drawing_gate_pass'] and summary['drawing_pass'],'Drawing gate failed')
    waivers=permit_status(gate,[summary['productStatus'],entry['productStatus'],gate['productStatus'],result['status']],allow_style)
    require(all(gate['acceptance'][k] is True for k in ('DRAWING_PASS','NETLIST_PASS','VISUAL_PASS','GEOMETRY_PASS','ELECTRICAL_REVIEW_PASS')),'Incomplete gate')
    require(not any(row.get('rule')=='VINA_TIE_REVIEW' for row in design['notes']),'VINA_TIE_REVIEW: see TI Rev.I figure 7')
    require(gate['designReview']['status']==design['status'],'Review mismatch')
    actual=read(board/'final_readback.json')['netlist']
    require({r+'.'+str(pin):(net or '') for r,items in actual.items() for pin,net in items.items()}==p['targetNetlist'],'Live netlist must match exactly')
    for key,n in p['targetNetlist'].items():
        ref,pin=key.split('.',1)
        require(actual.get(ref,{}).get(pin,'')==n,'Readback mismatch '+key)
    print('Schematic evidence matched',h,'designReview',design['status'],flush=True)
    if design['status']=='NO_PROFILE':print('No dedicated IC profile. Datasheet review is separate.',flush=True)

    return waivers

from archive_check import verify
def run(script,*args):
    subprocess.run([sys.executable,'-X','utf8',str(script),*map(str,args)],check=True)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    sub=ap.add_subparsers(dest='mode',required=True)
    for m in ('demo','showcase','project'):
        p=sub.add_parser(m)
        p.add_argument('--out',type=Path,required=True)
        p.add_argument('--cli',type=Path)
        if m=='project':
            p.add_argument('--independent',action='store_true')
            p.add_argument('--baseline',type=Path)
            p.add_argument('--allow-attr-style',action='store_true')
            for k in ('plan','sch-run','input','policy'):p.add_argument('--'+k,type=Path,required=True)
            p.add_argument('--attempts',type=int,default=4,choices=range(1,5),
                           help='bounded retries per placement, use 1 for a fixed routing order')
    a=ap.parse_args()
    cli=a.cli or os.environ.get('LCEDA_CLI') or shutil.which('lceda-pro')
    require(cli and Path(cli).is_file(),'Missing lceda-pro CLI. Supply --cli path')
    cli=Path(cli).resolve()
    os.environ['PATH']=str(cli.parent)+os.pathsep+os.environ.get('PATH','')
    os.environ['PYTHONDONTWRITEBYTECODE']='1'
    require(shutil.which('lceda-pro') and Path(shutil.which('lceda-pro')).resolve()==cli,'Expected lceda-pro executable')
    out=a.out.resolve()
    require(not out.exists(),'Choose a new --out directory')
    warnings=[];before=None;after=None
    if a.mode=='showcase':
        out.mkdir(parents=True)
        print('RC30 TEST FIXTURE. No real EDA evidence.',flush=True)
        ex=sch.parent/'examples/gpt-tps'
        run(sch/'clean.py','draw','--recipe',ex/'dsjr13-revB.json','--inspect',ex/'dsjr-inspect.json','--frame',ex/'dsjr-frame.json',
            '--out',out/'sch','--attempts',2,'--max-crossings',0,'--fast','--tune')
        plan=out/'sch/plan.json'
        source=pcb/'examples/dsjr13-empty.epro2'
        policy=pcb/'examples/dsjr13-right.json'
        require(design_review.review(read(plan))['status']=='NO_FINDINGS','Fixture profile failed')
        before=verify(source,read(plan))
    elif a.mode=='demo':
        print('TEST FIXTURE ONLY. No live verification.',flush=True)
        out.mkdir(parents=True)
        run(sch/'clean.py','demo','--out',out/'sch','--max-crossings',0)
        plan=out/'sch/plan.json'
        source=pcb/'examples/empty-tps.epro2'
        policy=pcb/'examples/automatic.json'
    else:
        plan=a.plan.resolve()
        source=a.input.resolve()
        policy=a.policy.resolve()
        before=verify(source,read(plan))
        warnings=check_live(plan,a.sch_run,a.allow_attr_style)
        settings=read(policy)
        if a.independent:
            require(a.baseline and a.baseline.is_file(),'Use first reviewed board.json via --baseline')
            require(not settings.get('powerCell'),'Independent run cannot use powerCell')
        if any(part.get('lcsc')=='C15483' for part in read(plan)['parts']):
            require(settings.get('quality',{}).get('near'),'CAP_DISTANCE_REQUIRED')
        require(settings.get('quality') and settings.get('legend'),'RC30 requires explicit quality and legend. See RC30.md')
        require(any(settings['quality'].get(k) for k in ('near','rows','maxLength','neck')),'Missing engineering constraints')
        require(source.is_file() and policy.is_file(),'Need blank PCB and policy')
        out.mkdir(parents=True)
        if a.independent and out.name.startswith('layout-'):
            print('Independent baseline SHA256',pin_baseline(out,a.baseline),flush=True)
    run(sch/'plan_tool.py','pcb-intent','--plan',plan,'--out',out/'intent.json')
    run(pcb/'scripts/launch.py','project','--input',source,'--plan',plan,'--intent',out/'intent.json',
        '--policy',policy,'--attempts',getattr(a,'attempts',1),'--out',out/'pcb',
        *(['--baseline',a.baseline.resolve()] if getattr(a,'baseline',None) else []),
        *(['--independent'] if getattr(a,'independent',False) else []))
    run(pcb/'scripts/launch.py','pcb','audit','--run',out/'pcb/evidence')
    report=read(out/'pcb/project-report.json')
    require(report['status']=='OFFLINE_OK' and report['metrics']['status']=='PASS','Review PCB evidence')
    if before:
        require(before['sha256']==report['inputSHA256'],'Source changed during routing')
        after=verify(out/'pcb'/report['project'],read(plan))
        require(after['sha256']==report['outputSHA256'],'Candidate changed during routing')
    write(out/'handoff.json',dict(mode=a.mode,archiveBefore=before,archiveAfter=after,retainedWarnings=warnings,status='OFFLINE_OK',release='BLOCKED',
          livePCB='NOT_CHECKED',sourcePlanHash=read(out/'intent.json')['sourcePlanHash'],
          project=report['project'],blockers=report['blockers']))
    print('OFFLINE_OK. Import a copy, rebuild copper and check DRC. Release BLOCKED.')
if __name__=='__main__':
    try:main()
    except Exception as e:
        print('BLOCKED',str(e)[:500],file=sys.stderr)
        sys.exit(2)
