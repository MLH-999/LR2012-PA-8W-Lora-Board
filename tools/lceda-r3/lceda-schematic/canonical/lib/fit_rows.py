"""Fit occupied rows and columns above the title block using measured extents."""
import math
from . import textmodel

def fit(plan,recipe):
    rows=[r.split() for r in recipe['rows']]
    cols=sorted({i for r in rows for i,t in enumerate(r) if t!='.'})
    rows=[[r[i] if i<len(r) else '.' for i in cols] for r in rows if any(t!='.' for t in r)]
    loc={t.partition('@')[0]:(i,j) for j,row in enumerate(rows) for i,t in enumerate(row) if t!='.'}
    xmin,ymin,xmax,ymax=plan['pageBounds']
    for k in plan['keepouts']:
        if k['id']=='TITLE_BLOCK' and k['rect'][1]<=ymin:ymin=max(ymin,k['rect'][3])
    bounds=[[[0,0] for _ in cols],[[0,0] for _ in rows]]
    for c in plan['parts']:
        ref=c['ref'];x,y=c['x'],c['y'];idx=loc[ref]
        a,b,d,e=plan['bodies'][ref]
        pts=[(a,b),(d,e)]+list(plan['pins'][ref].values())
        for l in plan['labels']:
            if l['ref']==ref:
                rect,_=textmodel.label_text_box(plan,l)
                if rect:pts.extend([rect[:2],rect[2:]])
        for u,v in pts:
            for axis,delta in enumerate((u-x,y-v)):
                span=bounds[axis][idx[axis]]
                side=int(delta>0)
                span[side]=max(span[side],5*math.ceil(abs(delta)/5-1e-6))
    def axis_pos(spans,size,requested):
        space=5*math.floor(size/5)-45
        widths=sum(a+b for a,b in spans)
        count=len(spans)-1
        if widths+20*count>space:raise ValueError('FIT_CAPACITY need '+str(widths+20*count+45)+' available '+str(size))
        gap=min(60,5*math.floor((space-widths)/max(count,1)/5))
        offsets=[0]
        for (_,last),(first,_) in zip(spans,spans[1:]):
            offsets.append(offsets[-1]+last+gap+first)
        remaining=space-spans[0][0]-spans[-1][1]-offsets[-1]
        inc=min(max(0,requested-gap-40),5*math.floor(remaining/max(count,1)/5))
        return [v+i*inc for i,v in enumerate(offsets)]
    axes=[axis_pos(b,s,d) for b,s,d in zip(bounds,[xmax-xmin,ymax-ymin],recipe.get('pitch',[90,100]))]
    return dict(recipe,rows=[' '.join(v) for v in rows],axes=axes)


def violations(plan):
    x,y,X,Y=plan['pageBounds']
    hits=[]
    def check(key,box):
        a,b,c,d=box
        if a<x or b<y or c>X or d>Y:
            hits.append(dict(object=key,rect=box,obstacle='PAGE_BOUNDS',limit=plan['pageBounds']))
        for k in plan.get('keepouts',[]):
            l,m,r,s=k['rect']
            if c>l and d>m and a<r and b<s:
                hits.append(dict(object=key,rect=box,obstacle=k['id'],limit=k['rect']))
    for ref,body in plan['bodies'].items():
        check(ref,body)
    for ref,pins in plan['pins'].items():
        for pin,xy in pins.items():
            check(ref+'.'+pin,list(xy)*2)
    return hits
