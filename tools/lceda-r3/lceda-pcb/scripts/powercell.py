"""Parameterized candidate for the 13-part DSJR, VIN right, J1/J2 horizontal. All geometry must pass independent audit."""
from core import *
def cell(b, offset=3.5, pitch=3.0, lift=.75, spacing=4.85):
    x,y,a=b['fixed']['U1']
    check(a==270 and all(abs(b['fixed'][k][1]-y)<1e-6 and b['fixed'][k][2]==0 for k in ['J1','J2']),'CELL_ANGLE')
    check(b['fixed']['J1'][0]-x>13 and x-b['fixed']['J2'][0]>14,'CELL_CONNECTOR')
    check(b['parts']['U1']['lcsc']=='C15483' and set(b['parts'])==set('U1 J1 J2 L1 C1 C2 C3 C4 C5 C6 R1 R2 R3'.split()),'CELL_PROFILE')
    expected={'C1':'C15850','C2':'C15850','C3':'C45783','C4':'C45783','C5':'C45783','C6':'C14663',
              'R1':'C22935','R2':'C22827','R3':'C22935','J1':'C124375','J2':'C124375','L1':'C3033018'}
    for k,code in expected.items():check(b['parts'][k]['lcsc']==code,'CELL_PART '+k)
    check(b['parts']['J1']['pads']['1']['net']=='VIN' and b['parts']['J2']['pads']['1']['net']=='VOUT','CELL_IO')
    check(b['parts']['U1']['pads']['13']['net']=='VIN','CELL_MODE')
    check(3.3<=offset<=3.9 and 2.4<=pitch<=3.15 and 4.6<=spacing<=5.6,'CELL_RANGE')
    def X(u):return round(x+u,6)
    def Y(v):return round(y+v,6)
    pos={}
    def put(k,u,v,a=0):pos[k]=[X(u),Y(v),a]
    put('L1',0,-spacing)
    for s,refs in [(1,['C1','C2']),(-1,['C3','C4','C5'])]:
        for i,c in enumerate(refs):put(c,s*(offset+i*pitch),lift,90)
    put('C6',-.6,4.05)
    put('R1',-4.95,4.55,90)
    put('R2',-3.1,4.55,270)
    put('R3',2,4.55,270)
    lines=[];vias=[]
    def track(n,l,w,*pts):
        for (u,v),(i,j) in zip(pts,pts[1:]):
            if math.dist((u,v),(i,j))>.00001:lines.append([n,l,X(u),Y(v),X(i),Y(j),w])
    def g(l,w,*pts):track('GND',l,w,*pts)
    def via(u,v,n='GND'):
        vias.append([n,X(u),Y(v),b['rules']['drill'],b['rules']['via']])
    for s,n in [(1,'SW1'),(-1,'SW2')]:
        track(n,1,.42,(s*1.45,-1.06),(s*1.45,-1.5))
        track(n,1,.62,(s*1.45,-1.5),(s*1.45,-spacing+1.45))
    level=lift+1
    for s,k,num in [(1,'J1',2),(-1,'J2',3)]:
        a0=s*offset; a1=s*(offset+(num-1)*pitch)
        g(1,.95,(a0,level),(a1,level))
        for i in range(num-1):via(s*(offset+(i+.5)*pitch),level)
        end=b['fixed'][k][0]+1.27-x
        g(2,1.05,(0,level),(end-s*.7,level),(end,level-.7),(end,0))
    via(0,2.68);via(0,-3.36)
    g(2,1.15,(0,2.68),(0,-3.36))
    g(1,.95,(0,1),(0,2.68))
    g(1,.95,(0,-1),(0,-3.36))
    g(1,.28,(-1.45,1),(-.5,1))
    g(1,.35,(0,4.05),(0,2.68))
    g(1,.35,(.1,4.05),(.1,4.35),(-.85,5.3),(-3.1,5.3))
    # rails
    track('VIN',1,.31,(1.45,-.44),(1.45,.94))
    track('VOUT',1,.31,(-1.45,-.44),(-1.45,0))
    for s,n in [(1,'VIN'),(-1,'VOUT')]:
        track(n,1,.62,(1.45*s,-.25),(2.35*s,-.25))
    end=b['fixed']['J1'][0]-1.27-x
    track('VIN',1,1.1,(2.35,-.25),(end-.65,-.25),(end-.4,0),(end,0))
    j=b['fixed']['J2'][0]-1.27-x
    track('VOUT',1,1.1,(-2.35,-.25),(-10.75,-.25),(-12.6,-2.1),(j+1.35,-2.1),(j,-.75),(j,0))
    # control
    track('FB',1,.2,(-1.45,.5),(-1.95,.5),(-2.45,1),(-2.45,3.15),(-3.10,3.80),(-4.95,3.80))
    track('PG',1,.2,(1.45,1.5),(1.45,3.25),(2,3.8))
    va=b['parts']['U1']['pads']['1']['net']
    check(va=='VINA' and b['parts']['C6']['pads']['1']['net']==va,'VINA_LOCAL')
    track(va,1,.3,(-1.3,4.05),(-1.3,1.7),(-1.5,1.5))
    track('VOUT',1,.3,(-4.95,5.3),(-4.07,6.18),(1.12,6.18),(2,5.3))
    track('VOUT',1,.3,(-4.95,5.3),(-9.45,5.3),(-10.75,4),(-10.75,-.25))
    return pos,lines,vias
