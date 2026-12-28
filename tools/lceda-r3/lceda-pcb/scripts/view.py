from core import *
from html import escape

def draw(b,d,m):
    pads=copper(b,d['placement']);body=bodies(b,d['placement'])
    a=board_area(b);x,y,w,h,r=b['outline']
    if b.get('source')=='DSF_SIMULATION':
        x,y,u,v=sh.union_all([*body.values(),*[g for _,_,_,g,_ in shapes(b,d['placement'],d['tracks'],d['vias'])]]).bounds
        x-=2;y-=2;w=u-x+2;h=v-y+2;a=box(x,y,x+w,y+h)
    W=1440;H=850
    scale=min(644/w,490/h)
    out=['<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="850" viewBox="0 0 1440 850"><rect width="1440" height="850" fill="#f2f5f6"/><g font-family="Arial,Microsoft YaHei,sans-serif">']
    def label(x,y,t,size,color='#143549',weight=400,align='start'):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{align}">{escape(str(t))}</text>')
    label(48,50,'LCEDA     /     PCB ROUTING LAB                                      02     •     TWO LAYERS',15,'#007767',700)
    demo=b['source']=='DSF_SIMULATION'
    label(46,104,'TPS62933F    /    Sandbox' if demo else b.get('title','TPS63020    /    GPT-TPS' if b.get('source')=='GPT-TPS_DEMO' else 'PCB    /    Route review'),39,'#103348',700)
    label(1392,56,'OFFLINE   /   NOT FOR FABRICATION',17,'#a54521',700,'end')
    label(1392,100,'DSF local detail     •     Unconfirmed process' if demo else f'{w:g} × {h:g} mm     •     Copper before pour',19,'#4c6774',400,'end')
    for layer,left in [(1,48),(2,748)]:
        col='#ff8966' if layer==1 else '#64bdff'
        label(left,155,'01     TOP COPPER' if layer==1 else '02     BOTTOM COPPER     /     X-RAY',17,'#183e54',700)
        tx=left+322-(x+w/2)*scale;ty=429+(y+h/2)*scale
        out.append(f'<g transform="translate({tx} {ty}) scale({scale} {-scale})" stroke-linejoin="round" stroke-linecap="round">')
        def shape(g,fill,stroke='none',th=.04):
            points=' '.join(f'{u:.4f},{v:.4f}' for u,v in g.exterior.coords)
            out.append(f'<polygon points="{points}" fill="{fill}" stroke="{stroke}" stroke-width="{th}"/>')
        def circle(x,y,r,c):out.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>')
        shape(a,'#102639','#345362',.07)
        for ko in b['keepouts']:shape(box(*ko),'#533741')
        for k,g in body.items():shape(g,'#152e41','#557481' if layer==1 else '#28475c')
        for _,(n,l,g) in pads.items():
            if not l&layer:shape(g,'#243f51')
        for n,l,u,v,i,j,t in d['tracks']:
            if layer!=l:continue
            color='#55d3b0' if n=='GND' else ('#e4a6ff' if n=='FB' else col)
            out.append(f'<path d="M{u},{v} L{i},{j}" fill="none" stroke="{color}" stroke-width="{t}"/>')
        for k,(n,l,g) in pads.items():
            if l&layer:shape(g,'#ffd681')
        for n,i,j,dr,diam in d['vias']:
            circle(i,j,diam/2,'#f6e0a4');circle(i,j,dr/2,'#081521')
        out.append('</g>')
        if layer==1:
            for k,g in body.items():
                u,v=g.centroid.coords[0]
                xx=tx+u*scale; yy=ty-v*scale
                out.append(f'<rect x="{xx-14}" y="{yy-9}" rx="4" width="28" height="18" fill="#071e30" opacity=".96"/>')
                label(xx,yy+4,k,12,'#ffffff',700,'middle')
    for i,(k,v) in enumerate([('PADS',m['pads']),('NETS',m['nets']),('SEGMENTS',m['tracks']),('VIAS',m['vias']),('COPPER LENGTH',str(m['length'])+' mm'),('MIN. GAP',str(m['minGap'])+' mm')]):
        u=[48,220,392,600,786,1100][i]
        label(u,730,k,14,'#476778',700);label(u,773,str(v),31,'#133348',700)
    label(48,821,'Green    GND        /        Violet    FB        /        Gold    Pads & vias        /        Coral and blue    Other tracks',15,'#4b6d7a')
    label(1392,821,'Geometry only     •     No thermal or power sign-off',15,'#95512a',400,'end')
    return ''.join(out+['</g></svg>'])
