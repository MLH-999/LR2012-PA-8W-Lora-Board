"""Read-only, single-board EPRO2 comparison. No claim about how the files were obtained."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from archive_check import documents, unique, verify, neat


def fingerprint(rows):
    material = sorted(json.dumps(x, sort_keys=True, ensure_ascii=False, allow_nan=False) for x in rows)
    return hashlib.sha256(json.dumps(material, ensure_ascii=False).encode()).hexdigest()


def groups_match(plan, rows):
    # Equal per-net segment totals can still hide a branch attached to the
    # wrong group on a distant section of the same global rail.
    def edge(a,b):
        return tuple(sorted(tuple(round(x,5) for x in pt) for pt in (a,b)))
    trees=plan.get('draft',{}).get('nets',[])
    if not trees:
        return False
    expected=Counter()
    for tree in trees:
        paths=[plan['wires'][i] for i in tree['indices']]
        expected[tree['net'],tuple(sorted(edge(a,b) for _,a,b in neat.segments(paths)))]+=1
    wires={uid:[] for uid,t,_ in rows if t=='WIRE'}
    nets={v['parentId']:v['value'] for _,t,v in rows if t=='ATTR' and v.get('key')=='NET'}
    for _,t,v in rows:
        if t=='LINE':
            wires[v['lineGroup']].append(edge((v['startX'],-v['startY']),(v['endX'],-v['endY'])))
    return expected==Counter((nets[uid],tuple(sorted(edges))) for uid,edges in wires.items())


def inspect(path, plan):
    data = dict(status='BLOCKED', issues=[])
    issues = data['issues']
    try:
        docs = documents(path)
        pages = [r for uid, r in docs['SCH_PAGE'] if uid == plan['pageUuid']]
        if len(pages) != 1:
            raise ValueError('TARGET_PAGE_NOT_UNIQUE')
        rows = pages[0]
        wires = {i for i, t, _ in rows if t == 'WIRE'}
        lines = [v for _, t, v in rows if t == 'LINE']
        names = Counter(v['parentId'] for _, t, v in rows if t == 'ATTR' and v.get('key') == 'NET')
        data.update(wireGroups=len(wires), lines=len(lines),
                    orphanNetAttrs=sum(names[i] for i in names.keys() - wires),
                    duplicateNetAttrs=sum(max(0, names[i]-1) for i in wires),
                    unnamedGroups=len(wires - names.keys()))
        if not wires or not lines:
            issues.append('EMPTY_SCHEMATIC_WIRES')
        for key in ('orphanNetAttrs', 'duplicateNetAttrs', 'unnamedGroups'):
            if data[key]:
                issues.append(key)
        if len(docs['PCB']) != 1:
            raise ValueError('EXPECTED_ONE_PCB')
        pcb = docs['PCB'][0][1]
        # Strict comparison of the serialized records. Identifier churn is
        # reported for review, never silently normalized into a match.
        kinds = ('COMPONENT', 'PAD_NET', 'LINE', 'VIA', 'POLY', 'POUR', 'POURED',
                 'ARC', 'FILL', 'STRING', 'RULE', 'LAYER_PHYS')
        data['pcbRecords'] = {t: fingerprint((i, v) for i, kind, v in pcb if t == kind) for t in kinds}
        data['pcbCounts'] = dict(Counter(t for i, t, v in pcb if t in kinds))
        data['archive'] = verify(path, plan)
        if not groups_match(plan, rows):
            issues.append('TREE_GROUP_DIFF_OR_MISSING_DRAFT')
        if not issues:
            data['status'] = 'ARCHIVE_MATCH'
    except Exception as exc:
        if str(exc) not in issues:
            issues.append(str(exc)[:240] or type(exc).__name__)
    return data


def compare(before, after, plan):
    values = [inspect(p, plan) for p in (before, after)]
    a, b = values
    issues = [key + ':' + msg for key, data in zip(('saved', 'reopened'), values)
              for msg in data['issues']]
    if not issues:
        for k in ('board', 'pcb', 'page', 'wireGroups', 'lines', 'planHash'):
            if a['archive'][k] != b['archive'][k]:
                issues.append('CHANGED_' + k)
        if a['archive']['sha256'] == b['archive']['sha256']:
            issues.append('IDENTICAL_BYTES_NO_INDEPENDENT_EVIDENCE')
    if 'pcbRecords' in a and 'pcbRecords' in b:
        issues.extend('PCB_RECORD_DIFF_' + k for k in a['pcbRecords']
                      if a['pcbRecords'][k] != b['pcbRecords'][k])
    return dict(status='BLOCKED' if issues else 'FILE_PAIR_MATCH_ONLY', issues=issues,
                saved=a, reopened=b, release='BLOCKED', sessionChange='NOT_VERIFIED',
                actualDRC='NOT_VERIFIED', ratlines='NOT_VERIFIED')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ('saved', 'reopened', 'plan', 'out'):
        ap.add_argument('--' + name, type=Path, required=True)
    a = ap.parse_args()
    try:
        plan = json.loads(a.plan.read_text(encoding='utf-8-sig'), object_pairs_hook=unique)
        report = compare(a.saved, a.reopened, plan)
        with a.out.open('x', encoding='utf8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        print(json.dumps({k:report[k] for k in ('status', 'issues', 'release')}, ensure_ascii=False))
        return 2 if report['issues'] else 0
    except Exception as exc:
        print(json.dumps(dict(status='BLOCKED', reason=str(exc)[:240], release='BLOCKED')))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
