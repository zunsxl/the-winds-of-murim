"""Lot-specific fittings for tight returns along the quay.

The full shop bench would lie in the two-metre lane at these points.
A narrow pin at the tapered post takes a removable square-headed rail.
All the work on it can come in with the shutters.
"""
from math import cos, pi, sin, tau

from build_shuangjin_doors_props import (
    BRASS, CANVAS, CORD, IRON, LINEN, PAPER, SACK, SIDES, WOOD,
)
from .quay_awnings import iron_shoe
from .quay_freight import FRESH_CUT, _binding, _timber
from .shipyard_stocks import CEDAR, RED
from .stocks_lifting import INDIGO


def _peg(m,hand):
    a,x = hand*187.25,hand*206
    iron_shoe(m,a,182,50)
    _timber(m,(a,-19,169),(a,-56,191),9,6.8,mat=FRESH_CUT,across=(1,0,0))
    _timber(m,(a,-20,193),(a,-61,193),11,6.8,mat=CEDAR,across=(1,0,0))
    _timber(m,(x-58,-58,202),(x+58,-58,202),8.9,9,mat=WOOD)
    m.turn(IRON,(a,-58),[(188,1.88),(208,2.13),(208,3.25),(210,3.25)],10)
    m.block((a,-38,187),(6.25,36,17))
    m.block((x,-58,202),(115,9,8.7))
    for s in SIDES:
        u = x+51*s
        m.box(RED,(u,-58,202),(5.71,9.74,9.92),.77)
        m.line(BRASS,[(u,-61,202),(u,-64,202)],2.37,12)
    return x


def _hook(m,x,y,h):
    m.line(IRON,[(x,-57,201),(x,-64,202),(x,-66,204)],1.82,9)
    _binding(m,[(x-2.75,y,h),(x-3,-64,203),(x,-64,206),
                (x+3,-64,203),(x+2.75,y,h),(x,y,h-4),(x-2.75,y,h)],1.09,7)


def _shuttle(m,x,y,z,length,colour):
    """Netting needle with an eye, serrated feet and wound twine."""
    h = z-length
    for s in SIDES:
        edge = x+s*5.11
        _timber(m,(edge,y,h),(edge,y,z-11),3.14,2.75,mat=FRESH_CUT,edge=.56)
        _timber(m,(edge,y,z-12),(x,y,z),3.14,2.75,mat=FRESH_CUT,edge=.37,tip=.58)
    _timber(m,(x,y,h+5),(x,y,z-23),10,2.5,mat=CEDAR,edge=.49)
    m.line(IRON,[(x,y,z-24),(x,y,z-10)],1.38,8)
    m.box(colour,(x,y,(h+z-17)/2),(14,6.44,length-33),2)
    for i in range(6):
        b=h+10+(length-37)*i/5
        m.line(colour if i!=2 else CORD,[(x-6.9,y-2.5,b),(x,y-3,b+1.5),
                                         (x+6.9,y-2.7,b+1.9)],1.35,7)
    _binding(m,[(x-6,y-1,h+18),(x-6,y-3,h+6),
                (x-10,y-3,h-2),(x-11,y-3,h-10)],1,7)


def needles(m):
    x = _peg(m,-1)
    for i,(length,drop,colour) in enumerate((
        (64,24,RED),(79,37,LINEN),(83,23,INDIGO),(73,35,RED),(64,27,SACK),
    )):
        a,z = x+19*(i-2),202-drop
        _hook(m,a,-64,z-10)
        _shuttle(m,a,-64,z,length,colour)
        m.block((a,-64,z-length*.52),(12,6,length*.91))
    # A wooden net gauge, marked at three different knot spacings.
    for s in SIDES:
        _binding(m,[(x+s*53,-55,205),(x+s*52,-59,208),(x+s*52,-63,203),
                    (x+s*52,-63,58),(x+s*46,-63,49),(x+s*40,-63,46)],1.24)
    _timber(m,(x-46,-61,48),(x+46,-61,48),12,5,mat=CEDAR,edge=1)
    for i in range(24):
        a = x-39+3.4*i
        m.line(IRON if i%4 else BRASS,[(a,-63.52,53.5),
                 (a,-63.54,45 if i%4==0 else 50)],.58,6)
    m.block((x,-61,48),(91,5,11))


def _tassel(m,x,y,head,length,colour):
    for j in range(12):
        a = tau*j/12
        u,v = cos(a),sin(a)
        m.line(colour if j%4 else CORD,[(x+1.9*u,y+1.9*v,head),
               (x+1.74*u,y+1.74*v,head-8),(x+3.76*u,y+3.76*v,head-length*.84),
               (x+5.71*u,y+5.71*v,head-length-j%3)],(1.47,1.4,1.36,.33),7)
    m.turn(BRASS,(x,y),[(head-10,4),(head-5.6,3.49),(head-4.9,4.27),
                         (head,4.14),(head+3,.71)],14)


def knotwork(m):
    """A lace of over-under turns sold with two long tassels for a prow."""
    x = _peg(m,1)
    _hook(m,x,-62,180)
    # Eight diagonal courses cross on alternating sides of their partners.
    # Stitch the outer turns back through the opposite edge.
    def point(i,j,side):
        return x+6.25*(i-j),-62+side*1.67*cos(pi*(i+j)),174-6.25*(i+j)
    for k in range(7):
        for side in SIDES:
            path = [point(k,n*.5,side) if side==1 else point(n*.5,k,side)
                    for n in range(13)]
            m.line(RED if k not in (1,5) else CORD,path,2.26,9)
    for side in SIDES:
        for i in (0,2,4):
            for j,sgn in ((0,-1),(6,1)):
                def turn(u,v):
                    return point(u,v,side) if side>0 else point(v,u,side)
                path = [turn(i+1-cos(pi*k/8),j+1.27*sgn*sin(pi*k/8))
                        for k in range(9)]
                m.line(RED,path,2.27,9)
    for hand in SIDES:
        a = x+hand*9
        _binding(m,[(x,-62,100),(a,-62,91),(a,-62,79)],2.18)
        m.turn(INDIGO,(a,-62),[(79,2),(82,4.5),(86,4.6),(89,2)],15)
        _tassel(m,a,-62,79,35+4*hand,RED)
    m.block((x,-62,137),(57,6,71))
    m.block((x,-62,63),(24,7,51))


def _round(m,centre,y,z,r,cover,band):
    # Pressed tea samples wrapped in paper with a vermilion shop seal.
    m.line(cover,[(centre,y+5,z),(centre,y+3,z),(centre,y-3,z),(centre,y-5,z)],
           (r-2,r,r,r-2),24)
    for k in range(16):
        angle = tau*k/16
        a,b = cos(angle),sin(angle)
        m.line(PAPER,[(centre+a*r*.61,y-4.5,z+b*r*.61),
                      (centre+a*(r-2),y-5,z+b*(r-2)),
                      (centre+a*r,y-3,z+b*r)],(.23,.64,.49),6)
    m.line(band,[(centre,y-4.91,z),(centre,y-5.47,z)],r*.64,24)
    # Two tapered tea leaves and an offset seal on the paper slip.
    m.box(PAPER,(centre,y-5.38,z),(r*.72,1,r*.98),.62)
    m.box(RED,(centre-2.51,y-5.91,z-4.3),(3.67,.52,3.67),.49)
    ink = y-6.02
    m.line(IRON,[(centre+2,ink,z-5),(centre+.39,ink,z-1),
                 (centre-.49,ink,z+2)],.38,6)
    for s in SIDES:
        h = 2.4 if s<0 else .21
        m.line(IRON,[(centre,ink,z+h-1),(centre+s*2,ink,z+h+1),
                     (centre+s*3.77,ink,z+h+3.9)],(.47,1.05,.23),7)
    for hand in SIDES:
        a = centre+hand*r*.47
        h = r*.86
        _binding(m,[(a,y+4,z-h),(a,y+1,z-h-2),(a,y-5,z-h),
                    (a,y-6,z),(a,y-5,z+h),(a,y+1,z+h+2),(a,y+4,z+h)],1.18)
    m.block((centre,y,z),(r*1.73,11,r*1.74))


def pressed(m):
    x = _peg(m,1)
    for i,colour in enumerate((INDIGO,RED,WOOD)):
        a = x+36*(i-1)
        _hook(m,a,-63,186)
        z = 163-23*(i==1)
        h = z-41-5*i
        for s in SIDES:
            _binding(m,[(a,-63,185),(a+s*7,-65,z+10),
                        (a+s*7,-65,h-10),(a,-65,h-22)],1.56)
        _round(m,a,-65,z,17,PAPER,colour)
        _round(m,a,-65,h,15.4,CANVAS,colour)
        _tassel(m,a,-65,h-20,12,colour)


def _chisel(m,x,z,w):
    m.turn(CEDAR,(x,-64),[(z-34,2.3),(z-31,3.87),(z-5,4),(z,2.88)],12)
    m.turn(IRON,(x,-64),[(z-32,4),(z-25,4.29)],10)
    m.turn(BRASS,(x,-64),[(z-6,4.36),(z-3,4.19)],10)
    m.turn(IRON,(x,-64),[(z-46,1.58),(z-30,2.91)],10)
    _timber(m,(x,-64,z-44),(x,-64,z-64-w),w,3.2,mat=IRON,tip=1.46,edge=.61)
    _timber(m,(x,-64,z-63-w),(x,-64,z-68-w),w*1.45,3.27,mat=BRASS,edge=.36)


def ship_tools(m):
    """The caulker's three irons, a square and a spare mallet."""
    x = _peg(m,1)
    for dx in (-47,47):
        _timber(m,(x+dx,-58,205),(x+dx,-58,63),6.13,6,mat=WOOD)
    for z in (179,151,74):
        _timber(m,(x-52,-58,z),(x+52,-58,z),9,6,mat=FRESH_CUT)
        for hand in SIDES:
            a = x+hand*47
            m.line(BRASS,[(a,-57,z),(a,-63,z)],2,10)
        m.block((x,-58,z),(104,6,9))
    for i in range(3):
        a = x-31+14*i
        _chisel(m,a,187-2*i,3+i*1.4)
        for z in (179,151):
            _binding(m,[(a-6,-59,z),(a-4,-68,z),(a,-69,z),
                        (a+4,-68,z),(a+6,-59,z)],1.56,6)
        m.block((a,-64,150),(9,8,72))
    a = x+22
    m.line(FRESH_CUT,[(a,-65,181),(a,-65,152),(a+4,-65,111)],(3.1,3.6,3.16),13)
    m.line(CEDAR,[(a-18,-65,173),(a-14,-65,173),(a+14,-65,173),(a+18,-65,173)],
           (7,9,9,7),14)
    for s in SIDES:
        m.line(IRON,[(a+10*s,-65,173),(a+14*s,-65,173)],9.42,14)
        b = a+7*s
        m.line(IRON,[(b,-58,162),(b,-73,162),(b,-73,166)],2.75,8)
    m.block((a,-65,173),(36,16,18))
    m.block((a+2,-65,137),(9,7,51))
    m.box(RED,(x-35,-64,83),(10,7,38),.81)
    m.box(FRESH_CUT,(x+2,-64,74),(70,6,10),.8)
    for i in range(15):
        b = x-25+4*i
        m.line(IRON,[(b,-67,78),(b,-67,71 if i%5==0 else 75)],.52,7)
    for b in (-35,27):
        m.line(BRASS,[(x+b,-60,74),(x+b,-68.41,74)],1.51,10)
    m.block((x,-64,74),(78,7,11))
