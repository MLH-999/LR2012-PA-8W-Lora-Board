"""Scale-independent offline review, using plan coordinates. It never changes the plan."""
from html import escape
from . import neat,geometry_engine,offline


def svg(p):
    m=neat.metrics(p); d=p.get('draft',{})
    ink='#143853'; tech='#15634e'; sym='#a3322c'; blue='#1648ae'
    left,bottom,right,top=p['pageBounds']
    allxy=[v for w in p['wires'] for v in neat.points(w)]
    allxy.extend(tuple(x) for pm in p['pins'].values() for x in pm.values())
    for a,b,c,e in list(p['bodies'].values())+list(d.get('parts',{}).values())+[u['box'] for u in d.get('nets',[])]:
        allxy.extend(((a,b),(c,e)))
    left=min(x for x,y in allxy)-40;top=max(y for x,y in allxy)+90
    width=max(720,max(x for x,y in allxy)-left+40)
    height=top-min(y for x,y in allxy)+65
    def xy(x,y):return f'{x-left:.2f},{top-y:.2f}'
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width*2}" height="{height*2}">',
         '<rect width="100%" height="100%" fill="#fff"/>',
         '<g font-family="Arial,Microsoft YaHei,sans-serif" stroke-linejoin="round">']
    def line(a,b,color=tech,w=1.1):
        out.append(f'<polyline points="{xy(*a)} {xy(*b)}" stroke="{color}" stroke-width="{w}" fill="none"/>')
    def label(x,y,t,size=7,c=ink,align='start',weight=500):
        out.append(f'<text x="{x-left:.2f}" y="{top-y:.2f}" fill="{c}" text-anchor="{align}" font-weight="{weight}" font-size="{size}">{escape(str(t))}</text>')
    def dot(x,y,r,c):out.append(f'<circle cx="{x-left}" cy="{top-y}" r="{r}" fill="{c}"/>')
    title=p['title']
    if len(title)>52:title=title[:51].rstrip()+chr(8230)
    label(left+25,top-32,title,16,ink,'start',700)
    label(left+width-25,top-31,'OFFLINE   /   NET REVIEW',9,tech,'end',700)
    line((left+25,top-47),(left+width-25,top-47),ink,.7)
    for net,a,b in neat.segments(p['wires']):line(a,b)
    for pt in neat.junctions(p['wires']):dot(*pt,2.35,tech)
    for item in geometry_engine.audit(p)['notices']:
        if item['code']=='WIRE_CROSSING':
            x,y=item['xy'];dot(x,y,2.1,'white');line((x-2.5,y),(x+2.5,y))
    for g in d.get('nets',[]):
        a,b,c,e=g['box'];label(a,b+1,g['net'],7,blue,'start',600)
    for l in p['labels']:
        a,b=offline.label_auto_wire(p,l);line(a,b);label(*b,l['net'],7,blue)
    for f in p['flags']:label(f['x'],f['y'],'GND',7,tech)
    for part in p['parts']:
        r=part['ref'];a,b,c,e=p['bodies'][r];pm=p['pins'][r];x,y=part['x'],part['y']
        if r[0] in 'RCL' and len(pm)==2 and all(k in pm for k in ('1','2')) and pm['1'][0]+pm['2'][0]==2*x and pm['1'][1]+pm['2'][1]==2*y:
            angle=-part['rot']
            out.append(f'<g transform="translate({xy(x,y)}) rotate({angle})" stroke="{sym}" stroke-width="1.1" fill="none">')
            dx=abs(pm['1'][0]-x)+abs(pm['1'][1]-y)
            n={'R':10,'L':16,'C':2}[r[0]]
            out.append(f'<path d="M {-dx} 0 H {-n} M {n} 0 H {dx}"/>')
            out.append({'R':'<rect x="-10" y="-4" width="20" height="8"/>','L':'<path d="M -16 0 a4 4 0 0 1 8 0 a4 4 0 0 1 8 0 a4 4 0 0 1 8 0 a4 4 0 0 1 8 0"/>','C':'<path d="M -2 -8 V 8 M 2 -8 V 8" stroke-width="1.7"/>'}[r[0]])
            out.append('</g>')
        else:
            e=max([e]+[v+6 for k,(u,v) in pm.items() if p['pinRot'][r+'.'+k] in (0,180)])
            out.append(f'<rect x="{a-left}" y="{top-e}" width="{c-a}" height="{e-b}" stroke="{sym}" stroke-width="1" fill="#fffdf6"/>')
            for k,(u,v) in pm.items():
                rot=p['pinRot'][r+'.'+k]
                end={0:(c,v),180:(a,v),270:(u,b),90:(u,e)}[rot]
                line((u,v),end,sym)
                pin=p.get('pinNames',{}).get(r,{}).get(k,k)
                if rot in (0,180):
                    side=1 if rot==180 else -1
                    label(end[0]+side*3,v-2.3,pin,6.7,ink,'start' if side>0 else 'end')
                    if pin!=k: label((u+end[0])/2,v+2,k,5.8,sym,'middle')
                else:label(u,end[1]+(4 if rot==270 else -8),pin,6,ink,'middle')
        a,b,_,_=d.get('parts',{}).get(r,[a,e+6,c,e+25])
        label(a,b+12,r,7.4,ink,'start',700);label(a,b+1,part['value'],7,blue)
        for k,pt in pm.items():
            if r+'.'+k in p['nc']:label(pt[0]-3,pt[1]-2,'×',8,sym)
    line((left+25,top-height+36),(left+width-25,top-height+36),ink,.5)
    label(left+25,top-height+17,'OFFLINE   /   Simplified symbols   •   Check library attributes and DRC in EDA',8,ink)
    label(left+width-25,top-height+17,f"{len(p['parts'])} PARTS    {m['crossings']} CROSSINGS    {m['corners']} BENDS",8,tech,'end',700)
    return '\n'.join(out+['</g></svg>'])
