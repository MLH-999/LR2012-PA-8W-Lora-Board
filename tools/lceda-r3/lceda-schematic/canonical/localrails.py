"""Split only selected global-rail branches for a second offline drawing attempt."""
import argparse
from clean import read,write
from pathlib import Path
from copy import deepcopy
from collections import Counter

def separate(recipe,pins):
    new=deepcopy(recipe)
    available={k+'.'+str(i):n for k,p in recipe['parts'].items() for i,n in p['nets'].items()}
    wanted=list(pins)
    if not wanted or len(set(wanted))!=len(wanted):raise ValueError('EMPTY_OR_DUPLICATE_PIN')
    rows=recipe.get('railGroups',[])
    if not rows:raise ValueError('NEED_EXPLICIT_RAIL_GROUPS')
    counts=Counter()
    for row in rows:
        if not isinstance(row,list) or not row or any(x not in available for x in row):raise ValueError('UNKNOWN_GROUP_OR_PIN')
        nets={available[x] for x in row}
        if len(nets)!=1 or not nets<=set(recipe['globalNets']):raise ValueError('NON_GLOBAL_OR_MIXED_NET')
        counts.update(row)
    if any(v!=1 for v in counts.values()) or any(counts[k]!=1 for k in wanted):raise ValueError('NON_UNIQUE_RAIL_PIN')
    groups=[[p for p in row if p not in wanted] for row in rows]
    new['railGroups']=[row for row in groups if row]+[[k] for k in wanted]
    return new

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--recipe',required=True);ap.add_argument('--split',nargs='+',required=True)
    ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args()
    import json
    obj=separate(read(a.recipe),a.split)
    with a.out.open('x',encoding='utf8') as f:json.dump(obj,f,indent=2,ensure_ascii=False)
    print('RECIPE_ONLY rerun draw, compare targetNetlist and verify in a fresh EDA copy')
