"""Goods and transfer equipment for D1's first two freight piers.

Measurements in cm in each piece's working frame. The cart uses the
same axle, chocks and shafts as the carrier outside the tally room.
"""

from math import cos, sin, tau

from build_shuangjin_doors_props import (
    BLUE, BRASS, CANVAS, IRON, LINEN, PAPER, SACK, SEAM, SIDES, STRAW, WOOD,
)
from .mooring_gear import capstan, cleat, spar_cradle
from .packers_shade import shade
from .quay_freight import FRESH_CUT, _binding, _seal, _timber, handcart
from .quay_scales import balance
from .rigging_bench import rack, rigging_bench
from .sail_hoist import swing
from .shipyard_stocks import CEDAR, RED
from .stocks_lifting import INDIGO
from .wharf_crane import crane


def _carrier_mark(m,x,y,z,side):
    """Stamp the carrier's double wave on a red-rimmed plank."""
    m.line(RED,[(x,y,z),(x,y+side*2,z)],10,16)
    m.line(BRASS,[(x,y+side*1.6,z+4.5),(x,y+side*2.3,z+4.5)],2.4,12)
    for h in (-.3,-3.8):
        m.line(LINEN,[(x+j,y+side*2.1,z+h+sin(.56*j)) for j in range(-7,8)],.65,5)


def _roll(m,mat,y,z,l,r):
    """Reed cores with a loose spiral of cloth visible on each cut end."""
    x = -60
    a,b = x-l/2,x+l/2
    m.line(mat,[(a,y,z),(a+2,y,z),(b-2,y,z),(b,y,z)],(r-1,r,r,r-.9),20)
    m.line(FRESH_CUT,[(a-3,y,z),(b+2,y,z)],2.8,12)
    for sign in SIDES:
        path = []
        for i in range(56):
            arc = .17*tau+i*tau/16
            radius = 3.8+i*(r-4.5)/55
            path.append((x+sign*(l/2+.11),y+radius*cos(arc),z+radius*sin(arc)))
        m.line(LINEN if mat != LINEN else SACK,path,.51,5)
        u = x+sign*l*.33
        m.line(RED if mat==SACK else BLUE,[(u-2,y,z),(u+2,y,z)],r+.31,20)
        _binding(m,[(u,y+(r+1)*cos(tau*j/20),z+(r+1)*sin(tau*j/20))
                    for j in range(21)],.85,6)


def cloth_cart(m):
    """A six-bolt consignment, with folding stakes and a roped top roll."""
    handcart(m)
    for s in SIDES:
        for x in (-113,-12):
            _timber(m,(x,43*s,56),(x,47*s,127),6,6,mat=CEDAR,edge=.7)
            m.box(IRON,(x,46.5*s,121),(6.9,7.1,7),.48)
            m.line(BRASS,[(x,47*s,123),(x,51*s,123)],1.5)
        for h in (75,101):
            m.box(WOOD,(-62,46*s,h),(130,4.7,8),.86)
        _carrier_mark(m,-63,s*48,101,s)
        # Diagonal hitches clear the cotters above the two wheels.
        u = -59+s*29
        _binding(m,[(u-13,-44,56),(u-6,-48,94),(u-4,-47,106),
                    (u,-15,131),(u+6,0,134),(u+9,16,131),
                    (u+11,47,106),(u+13,48,92),(u+16,45,53)],1.74)
    for y,z,l,mat in ((-27,69,109,INDIGO),(0,69,120,SACK),(27,69,114,CANVAS),
                      (-14,93,121,SACK),(14,93,114,BLUE),(0,117,120,LINEN)):
        _roll(m,mat,y,z,l,13.1)
    m.block((-61,0,85),(127,92,60))
    m.block((-61,0,122),(121,38,20))
    _seal(m,-14,-49,95,-1)


def _skids(m,w,d):
    for x in (-.36*w,0,.36*w):
        m.box(WOOD,(x,0,5.5),(14,d,11),1.3)
    for i in range(6):
        m.box(FRESH_CUT if i==2 else WOOD,(0,(i-2.5)*d/6,14.5),
              (w,d/6-.55,7),1)
        for side in SIDES:
            m.turn(IRON,(side*.36*w,(i-2.5)*d/6),[(16.5,1.6),(18.28,1.37)],7)
    m.block((0,0,9),(w,d,18))


def _pack(m,x,y,z,w,d,h,mat):
    """Stuffed bales with a pinched waist and gathered end corners."""
    def power(t):
        return abs(t)**.38*(1 if t>=0 else -1)

    def shape(a,b,level):
        ripple = 0 if level in (0,h) else 1
        return [(x+a*power(cos(t)),y+b*power(sin(t)),
                 z+level+ripple*.92*sin(3*t+.13*x)) for t in (i*tau/24 for i in range(24))]
    a,b = w/2,d/2
    m.loft(mat,[shape(a-u,b-v,level) for u,v,level in
                ((9,7,0),(3,2,5),(0,0,11),(1.2,.8,.48*h),(0,0,h-11),
                 (3,2,h-5),(10,9,h))])
    for s in SIDES:
        u = x+s*a*.5
        _binding(m,[(u,y+v,z+c) for v,c in
                    ((-b,10),(-b,h-11),(-b+2,h-5),(-b+9,h+.37),(b-9,h+.37),
                     (b-2,h-5),(b,h-11),(b,10),(b-2,5),(b-8,-.25),
                     (-b+8,-.25),(-b+2,5),(-b,10))],1.31,6)
    path = shape(a-.75,b-.6,.48*h)
    _binding(m,path+path[:1],1.38,6)
    m.block((x,y,z+h/2),(w-3,d-3,h))


def bales(m):
    """A split load beside the pier, with its third tier partly collected."""
    _skids(m,249,157)
    for i in range(2):
        for j in range(2):
            x = (i-.5)*121
            y = (j-.5)*74
            _pack(m,x,y,18,117,69,58,SEAM if i+j else INDIGO)
            _pack(m,x-2,y+1,77,116,69,53,(SACK,STRAW,BLUE,SACK)[i*2+j])
    _pack(m,-44,-8,131,126,80,65,CANVAS)
    for s in SIDES:
        _seal(m,89,1+s*71.8,106,s)
    for y in (-31,14):
        _binding(m,[(-121,y,13),(-125,y,120),(-116,y,165),
                    (-103,y,192),(-86,y,198),(4,y,198),(17,y,195),
                    (84,y,133),(113,y,130),(121,y,121),(125,y,16)],1.83)
    m.box(RED,(83,42,132),(35,41,3.2),1.3)
    m.box(PAPER,(82,39,134),(27,37,1),.18)
    m.box(CEDAR,(74,42,136),(4,29,3.3),.49)


def _tun(m,x,y,z,r,h,mark):
    """Staves bowed out between two pairs of hoops. Recess the lid
    below the top chime and drive a cross key through the bung.
    """
    staves = ((0,.88),(.055,.9),(.35,.987),(.56,1),(.8,.964),(1,.88))
    for i in range(18):
        t = tau*i/18
        def section(level,scale):
            return [(x+(r*scale+dr)*cos(t+dt),y+(r*scale+dr)*sin(t+dt),z+h*level)
                    for dr,dt in ((-3.3,-.164),(.0,-.17),(.0,.17),(-3.3,.164))]
        m.loft(WOOD if i not in (1,7,11) else CEDAR,[section(*s) for s in staves])
    for level,scale in ((.09,.91),(.26,.96),(.76,.974),(.93,.914)):
        c = z+h*level
        u = scale*r
        a = -1 if level>.5 else 1
        m.turn(IRON,(x,y),[(c-3,u-1.7),(c-2.7,u+1.65-.7*a),
                            (c+2.7,u+1.65+.7*a),(c+3,u-1.7)],20)
        for i in range(5):
            t = tau*i/5
            m.line(BRASS,[(x+(u+p)*cos(t),y+(u+p)*sin(t),c) for p in (0,2.6)],1.4,8)
    # Fill the small stave gaps with a deep shadow below the chamfer.
    m.turn(WOOD,(x,y),[(z+3,r*.849),(z+h*.51,r*.94),(z+h-6,r*.858)],18)
    top = z+h-4
    m.turn(FRESH_CUT,(x,y),[(top-3,r*.84),(top,r*.841)],18)
    for a in SIDES:
        m.box(WOOD,(x+a*r*.44,y,top+1.4),(5.6,r*1.29,3.7),.67)
    m.turn(mark,(x,y),[(top,7),(top+2,8),(top+4,7)],14)
    m.box(FRESH_CUT,(x+.8,y,top+4.4),(4.6,12.5,2.1),.41)
    m.block((x,y,z+h*.5),(r*1.71,r*1.71,h))


def oil_casks(m):
    _skids(m,217,179)
    for j in SIDES:
        _tun(m,-57,j*43,18,41,121,RED)
        _tun(m,45,j*41,18,38,103,BLUE)
    # Two chocks bridge the runners. Lash through the iron lifting
    # eyes so the outer pair can be discharged separately.
    for x,top in ((-57,139),(45,121)):
        _binding(m,[(x-17,-85,16),(x-17,-86,98),(x-16,-80,top-4),
                    (x-14,-73,top+1),(x-10,-22,top+3),(x-14,72,top+1),
                    (x-16,79,top-6),(x-17,85,92),(x-17,87,15)],1.92)
    for y in (-55,55):
        m.box(WOOD,(-6,y,21),(19,19,7),1)
    _seal(m,-72,-82,84,-1)


def cargo(m):
    (crane, shade, cloth_cart, bales, balance, oil_casks, capstan,
     spar_cradle, swing, cleat, rack, rigging_bench)[m.number](m)
