"""Transferring a half-furled sail to the sail loft by pier two.

A low gin on three shoes faces seaward. One cranked drum and two blocks
raise the bight of a bridle. The battens and the loose foot still hang
below the yard. Working coordinates in cm before bottom centring.
"""

from math import cos, pi, sin, tau

from build_shuangjin_doors_props import BRASS, CANVAS, IRON, LINEN, SIDES, WOOD
from .quay_freight import FRESH_CUT, _axle, _binding, _timber, _windlass
from .shipyard_stocks import CEDAR
from .stocks_lifting import INDIGO, _axis, _seize
from .stocks_work import OILSKIN, PATCH
from .wharf_cloth import bolt
from .wharf_crane import _sheave

HEAD = 219
YARD_Z = 298


def _shoe(m):
    for y in (-166,166):
        m.box(WOOD,(-30,y,11),(397,34,22),1.8)
        m.block((-30,y,11),(397,33,22))
        for x in (-178,25,121):
            m.box(IRON,(x,y,14),(22,37,21),1.6)
            m.turn(BRASS,(x,y),[(23,5),(26,4.6),(28,3.7)],10)
    for x in (-177,33):
        m.box(WOOD,(x,0,26),(37,415,25),1.6)
        m.block((x,0,26),(37,415,25))
        for sign in SIDES:
            m.box(IRON,(x,sign*197,27),(39,12,27),1.7)
    # Heel blocks, spindle cheeks and the pawl on the near rail.
    for s in SIDES:
        m.box(CEDAR,(-174,36*s,81),(22,13,128),1.3)
        _timber(m,(-179,36*s,138),(-67,36*s,25),12,14)
        m.box(WOOD,(-114,36*s,18),(157,18,22),1.2)
        m.block((-174,36*s,84),(21,13,125))
        _axis(m,(-177,36*s,138),(-67,36*s,25),12,4)
    _windlass(m)


def _legs(m):
    for s in SIDES:
        toe = (32,s*170,29)
        peak = (69,s*8,688)
        _timber(m,toe,peak,29,27,tip=.76)
        _axis(m,toe,peak,24,16)
        for d in (77,375,636):
            _seize(m,toe,peak,d,14.6-d*.005,5,2.1)
        _timber(m,(-203,s*164,13),(60,s*62,472),21,22,tip=.72)
        _axis(m,(-203,s*164,13),(60,s*62,472),17,12)
        _timber(m,(155,s*165,17),(42,s*128,211),17,19)
        _axis(m,(155,s*165,17),(42,s*128,211),16,6)
        # These two trailing stays take the weight of the slung sail.
        _binding(m,[(-213,166*s,17),(-219,169*s,26),(-99,14*s,617),(-99,7*s,623),(-100,0,623)],2.9)
    _timber(m,(53,-103,362),(53,103,362),17,19,across=(1,0,0))
    # Twin knees leave a clear run straight up the middle from
    # the cranked winch to the groove in the head block.
    for side in SIDES:
        a,b = (56,side*72,362),(189,side*14,661)
        _timber(m,a,b,19,21,tip=.77)
        _axis(m,a,b,18,7)
    _timber(m,(-128,0,600),(288,0,700),25,25,tip=.93)
    _axis(m,(-128,0,600),(288,0,700),24,8)
    for u in (27,174,195,357,379):
        _seize(m,(-128,0,600),(288,0,700),u,12.2,4,2.1)
    _axle(m,IRON,65,645,[(-39,5.1),(39,5.1)],14)
    for s in SIDES:
        m.line(BRASS,[(65,s*36,645),(65,s*41,645)],6.6,10)


def _fall(m):
    head_pin = _sheave(m,HEAD,598,21,hanger=True)
    foot_pin = _sheave(m,HEAD,479,21,hanger=False)
    # Bight through the sheave cheeks cinches round the jib.
    for dy in SIDES:
        _binding(m,[(HEAD,dy*12,head_pin),(HEAD-3,dy*14,640),
                    (HEAD+2,dy*14,675),(HEAD+5,dy*10,699),
                    (HEAD+6,0,700)],3.2)
    tangent = 2.434
    path = [(-197+13.4*cos(tangent),0,119+13.4*sin(tangent))]
    path += [(HEAD+18*cos(t),0,598+18*sin(t))
             for t in (tangent*(1-i/13) for i in range(14))]
    path += [(HEAD+18*cos(t),0,479-18*sin(t)) for t in (i*pi/16 for i in range(17))]
    path += [(HEAD-18,0,582),(HEAD-3,0,head_pin)]
    _binding(m,path,2.47)
    m.line(IRON,[(HEAD,0,foot_pin+1),(HEAD+1,0,433),(HEAD+5,0,426),
                 (HEAD+13,0,428),(HEAD+16,0,436)],3.45,12)
    m.block((HEAD,0,542),(53,49,222))
    for s in SIDES:
        y = s*178
        path = [(HEAD+7,s*3,432),(HEAD+5,s*97,367),(HEAD-11,y,305),
                (HEAD-14,y,295),(HEAD-9,y,286),(HEAD,y,283),
                (HEAD+12,y,292),(HEAD+12,y,306),(HEAD+5,y,310),
                (HEAD-6,y,311),(HEAD-11,y,303)]
        _binding(m,path,3.15)
        _axis(m,path[0],path[2],8,9)


def _rig(m):
    x = HEAD
    # The foot is still loose. The three bamboo battens above it
    # hold alternate folds toward and away from the prevailing wind.
    bars = ((298,302,12,0),(247,287,6,-10),(190,255,6,8),(131,242,7,-8))
    for i,(z,width,r,dx) in enumerate(bars):
        m.line(WOOD if not i else FRESH_CUT,[(x+dx,-width,z),(x+dx,width,z)],r,14)
        for side in SIDES:
            m.line(IRON,[(x+dx,side*(width-u),z) for u in (4,15)],r+.81,12)
        m.block((x+dx,0,z),(2*r+1,width*2,2*r+1))
    span = (274,257,236,212,201)
    def point(u,v):
        band = min(3,int(4*v))
        j = v*4-band
        a,b = span[band:band+2]
        y = (2*u-1)*(a+(b-a)*j)
        px = (8,-6,12,-3,5)
        z = (300,248,190,132,80)
        fold = sin(pi*j)
        depth = (13+7*band+19*sin(pi*u)**2-6*sin(12*u+band))*fold
        edge = max(0,4*v-3)
        return (x+px[band]*(1-j)+px[band+1]*j+(-1 if band%2 else 1)*depth
                +fold*4.6*sin(tau*6*u+3*v)+edge*10*sin(tau*5*u),
                y,z[band]*(1-j)+z[band+1]*j-10*sin(pi*u)*fold
                -edge*(5+17*u+21*abs(sin(pi*u*3))+4*sin(32*u)))
    def sample(i,j):
        if i in (0,39) or j in (0,31):
            return INDIGO
        if i in (1,8,23,38) or j in (1,29) or (11<=i<=14 and 18<=j<24):
            return PATCH
        if 31<=i<=33 and 4<=j<10:
            return CANVAS
        return OILSKIN
    def free(u,v):
        return .29*sin(4*pi*v)**2*sin(pi*u)+.57*max(0,v*4-3)**2
    bolt(m,(40,32),point,sample,free=free,gauge=1.24,rim=LINEN,repeats=(10,4))
    for z,width,r,dx in bars:
        for y in (0,*[s*(width-43) for s in SIDES]):
            _binding(m,[(x+dx+(r+.97)*cos(t),y+1.2*t/pi,z+(r+.96)*sin(t))
                        for t in (i*tau/14 for i in range(29))],1.53,7)
    m.block((x+6,0,185),(46,445,217))


def swing(m):
    _shoe(m)
    _legs(m)
    _fall(m)
    _rig(m)
