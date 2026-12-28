"""Small-board placer. Search local cardinal bands, keeping connector and IC poses fixed."""
from core import *

def build(b,pitch):
    pos=dict(b['fixed']);r=b['rules'];grid=.05
    def geom(k,pose):
        one=dict(parts={k:b['parts'][k]});loc={k:pose}
        return bodies(one,loc)[k],copper(one,loc)
    placed={k:geom(k,v) for k,v in pos.items()}
    area=board_area(b);inner=area.buffer(-r['edge'])
    keep=[box(*ko) for ko in b['keepouts']]
    def env(body,pads):return sh.union_all([body,*[p[2] for p in pads.values()]]).bounds
    for name,anchor,side,angle in b['packing']['groups']:
        check(name not in placed and anchor in placed,'PACK_ORDER '+name)
        dx,dy={'N':(0,1),'S':(0,-1),'W':(-1,0),'E':(1,0)}[side]
        x,y,_=pos[anchor]
        a,c,u,v=env(*placed[anchor])
        e,f,g,h=env(*geom(name,[0,0,angle]))
        startX=u-e if dx>0 else a-g if dx<0 else x
        startY=v-f if dy>0 else c-h if dy<0 else y
        winner=None;best=math.inf
        old=[item for _,q in placed.values() for item in q.values()]
        for delta in (0,.4,.8,1.4,2.4):
            for bias in (0,.5,-.5,1,-1,1.5,-1.5,2,-2):
                rating=delta*2+abs(bias)*1.8
                if rating>=best:continue
                px=startX+dx*(pitch+delta)+dy*bias;py=startY+dy*(pitch+delta)+dx*bias
                trial=[round(round(v/grid)*grid,5) for v in [px,py]]+[angle]
                body,pads=geom(name,trial)
                if not area.covers(body) or any(body.distance(other)<r['bodyGap'] for other,_ in placed.values()):continue
                if any(body.intersects(ob) for ob in keep):continue
                if any(not inner.covers(pt) or any(pt.distance(ko)<r['gap'] for ko in keep) or
                       any(pt.distance(o)<max(r['gap'],b.get('minPadGap',0)) for _,_,o in old)
                       for n,_,pt in pads.values()):continue
                for n,_,pt in pads.values():
                    dist=[pt.distance(o) for m,_,o in old if m==n]
                    if dist:rating+=min(dist)*(.4 if n=='GND' else 1)
                if rating<best:winner=(trial,body,pads);best=rating
        check(winner is not None,'PACK_NO_SPACE '+name)
        pos[name],body,pads=winner;placed[name]=(body,pads)
    return {k:v for k,v in pos.items() if k not in b['fixed']}
