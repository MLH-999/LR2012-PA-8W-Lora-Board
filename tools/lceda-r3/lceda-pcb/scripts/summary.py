"""Count actual attempts from layout-*/pcb/evidence; optionally compare to the first reviewed baseline."""
from grouping import *
from screen import regressions
from collections import Counter
import hashlib
import argparse

def collect(job,base=None):
    rows=[];totals=defaultdict(int);failures=Counter()
    totals['verifiedDraftFiles']=0
    for folder in sorted(job.glob('layout-*')):
        ev=folder/'pcb'/'evidence';f=ev/'trials.json'
        if not f.is_file():
            rows.append(dict(folder=folder.name,status='NO_TRIALS'));continue
        trials=load(f);values=stats(trials)
        for key,num in values.items():totals[key]+=num
        board=load(ev/'board.json')
        row=dict(folder=folder.name,**values)
        causes=Counter((x.get('reason') or 'COPPER_AUDIT').split(' ',1)[0]
                       for x in trials if x.get('status')!='PASS')
        row['failures']=dict(causes)
        failures.update(causes)
        row['draftFile']='NOT_VERIFIED'
        handoff=folder/'handoff.json'
        if handoff.is_file():
            report=load(handoff)
            name=report.get('project') or ''
            artifact=folder/'pcb'/name
            after=report.get('archiveAfter') or {}
            if (report.get('status')=='OFFLINE_OK' and name==Path(name).name
                and artifact.is_file() and after.get('status')=='ARCHIVE_MATCH'
                and after.get('sha256')==hashlib.sha256(artifact.read_bytes()).hexdigest()
                and board.get('sourcePlanHash')==after.get('planHash') and values['routePassed']):
                row['draftFile']='HASH_MATCH'
                totals['verifiedDraftFiles']+=1
        if base:row['baselineIssues']=regressions(base,board)
        if (ev/'route.json').is_file():
            d=load(ev/'route.json')
            row['layers']=metrics(board,d)
            row['geometry']=audit(board,d)
            row['advice']=advice(board,copper(board,d['placement']))
        rows.append(row)
    check(rows,'NO_LAYOUT_FOLDERS')
    return dict(totals=dict(totals),failures=dict(failures.most_common()),folders=rows,
                scope='OFFLINE_HISTORY_ONLY',release='BLOCKED')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--job',type=Path,required=True);ap.add_argument('--baseline');ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args()
    data=collect(a.job,load(a.baseline) if a.baseline else None)
    with a.out.open('x',encoding='utf8') as f:json.dump(data,f,ensure_ascii=False,indent=1)
    print(json.dumps(data['totals']))
    if any(x.get('baselineIssues') or x.get('draftFile')!='HASH_MATCH' or x.get('geometry',{}).get('errors') for x in data['folders']):
        print('REVIEW_HISTORY see',a.out)
