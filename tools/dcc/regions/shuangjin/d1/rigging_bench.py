"""Riggers' stock at the crane and tackle in repair by the second pier."""

from math import cos, pi, sin, tau

from build_shuangjin_doors_props import (
    BLUE, BRASS, CORD, IRON, LINEN, SACK, SIDES, WOOD,
)
from .quay_freight import FRESH_CUT, _binding, _rim, _timber
from .shipyard_stocks import CEDAR, RED
from .stocks_lifting import _seize


def _shroud(m,x,y,z,drop,radius,twine,turns):
    """Hank the standing rigging over a crossbar. Bind the waist."""
    path = []
    a = turns*.5
    for i in range(turns):
        # The line feeds round the beam, over the shoulder and back
        # under the lower falls. Vary their unequal free lengths.
        fall = drop+6*cos(i*1.44)
        for j in range(26):
            t = j*tau/26
            side = sin(t)
            width = (12+.058*fall)+6*cos(2*t+.5)
            along = x+(i-a+j/26)*1.88*radius
            path.append((along+3.6*side*side,
                         y+side*(width+3*cos(3*t+i*.3)),
                         z+10-fall*.5*(1-cos(t))))
    _binding(m,path,radius,6)
    v = z-drop*.48
    for j in range(3):
        reach = 9.3+.058*drop
        width = (a+.34)*radius*1.9
        ends = [(x+2+u,y+w,v+3*j) for u,w in
                ((-width+4,-reach), (width-4,-reach), (width,-reach+5),
                 (width,reach-5), (width-4,reach), (-width+4,reach),
                 (-width,reach-5), (-width,-reach+5))]
        m.line(BLUE if twine else RED,ends+ends[:1],1.86,7)
    m.block((x,y,z-drop*.5),((a+1)*radius*4,41,drop))


def rack(m):
    """Three hanks, a row of corks and the spare net knife."""
    for sign in SIDES:
        x = 165*sign
        m.box(WOOD,(x,0,8),(27,155,16),1.1)
        _timber(m,(x,0,8),(x,0,276),16,19)
        for end in SIDES:
            _timber(m,(x,67*end,9),(x,0,98),10,12,across=(1,0,0))
        _timber(m,(x,0,166),(x-sign*58,0,229),12,12)
        _seize(m,(x,0,0),(x,0,276),215,8,4,1.48)
        for z in (35,244,264):
            m.box(IRON if z!=244 else RED,(x,0,z),(18,20,9),1)
        m.turn(CEDAR,(x,0),[(274,8),(278,11),(290,9),(296,3)],10)
        m.block((x,0,8),(27,155,16))
        m.block((x,0,146),(17,19,267))
    m.line(WOOD,[(-192,0,236),(192,0,236)],9.4,16)
    m.block((0,0,236),(379,19,19))
    for x,drop,r,turns in ((-82,146,2.8,11),(4,189,3.2,10),(93,127,3.5,7)):
        _shroud(m,x,0,236,drop,r,x<1,turns)
    # Pegged floats dried in bunches of two on each end of the rail.
    for s in SIDES:
        for k in range(2):
            x = s*(174+9*k)
            y = (-1+2*k)*14
            z = 158-k*33-s*7
            _binding(m,[(x,4,233),(x,0,246),(x,y*.8,244),(x,y,206),(x,y,z-26)],1.42)
            m.turn(FRESH_CUT,(x,y),[(z-19,4),(z-13,9),(z-4,11),(z+6,11),
                                     (z+13,9),(z+20,3.6)],14)
            m.turn(RED if k else BLUE,(x,y),[(z-6,11.3),(z+3,11.5)],14)
            m.turn(CORD,(x,y),[(z+14,8.3),(z+17,6.8)],10)
        _timber(m,(s*163,13,125),(s*170,12,189),9,9,mat=IRON,tip=.44)
        _binding(m,[(s*165,9,154),(s*166,17,152),(s*172,17,149),(s*172,7,146)],1.64)


def _deadeye(m,x,y,z,r):
    """Thick round wooden deadeye with three counterbored holes."""
    m.turn(CEDAR,(x,y),[(z,r*.88),(z+2,r),(z+4,r),(z+5,r*.89),
                        (z+8,r*.89),(z+9,r),(z+11,r),(z+12,r*.88)],18)
    for i in range(3):
        t = pi*.5+i*tau/3
        u,v = x+cos(t)*r*.49,y+sin(t)*r*.49
        m.turn(WOOD,(u,v),[(z+11.6,r*.264),(z+12.29,r*.218)],12)
        m.turn(IRON,(u,v),[(z+11.9,r*.19),(z+12.5,r*.16)],12)
    _binding(m,[(x+r*.98*cos(t),y+r*.98*sin(t),z+6.4)
                for t in (tau*j/24 for j in range(25))],2.12)


def rigging_bench(m):
    """Fit a new sheave to a borrowed iron axle, deadeyes in easy reach."""
    for x in (-78,78):
        m.box(WOOD,(x,0,3.5),(21,78,7),.9)
        for s in SIDES:
            _timber(m,(x,s*31,4),(x,s*28,89),9,10)
        m.box(CEDAR,(x,0,74),(14,75,9),.77)
        m.box(WOOD,(x,0,31),(12,72,8),.82)
        m.block((x,0,45),(14,68,90))
    for s in SIDES:
        _timber(m,(-101,34*s,83),(101,34*s,83),16,5)
        _timber(m,(-78,29*s,32),(-23,31*s,81),7,6)
        m.box(IRON,(-79,34*s,83),(15,7,6),.72)
    m.box(WOOD,(0,0,33),(174,14,9),1.11)
    for j in range(5):
        y = (j-2)*16
        m.box(WOOD if j%2 else FRESH_CUT,(0,y,94),(206,15.7,8),.79)
    m.block((0,0,85),(204,77,26))
    # Bare cheeks of the open tackle, holes picked out in brass.
    for s in SIDES:
        y = 11*s
        m.box(WOOD,(-51,y,113),(67,6,30),2.1)
        m.box(RED,(-54,y,113),(12,7,31.6),.85)
        for x in (-76,-27):
            m.line(BRASS,[(x,y,112),(x,y+5*s,112)],3.5,12)
    m.line(IRON,[(-53,-23,117),(-53,29,117)],3.26,14)
    _rim(m,CEDAR,(-53,0,117),[(3,-6),(15,-6),(17,-5),(17,-3),
                             (14,-1.5),(14,1.5),(17,3),(17,5),(15,6),(3,6)],24)
    m.block((-51,0,115),(67,29,34))
    _deadeye(m,61,9,98,24)
    _deadeye(m,9,-11,98,18)
    _deadeye(m,68,6,110.5,19)
    m.block((42,0,111),(105,60,26))
    # Seizing twine, a pair of wedges and a worn block mallet.
    for i,x in enumerate((-84,11)):
        y = 25
        m.turn(CEDAR,(x,y),[(98,8),(101,8),(102,3),(121,3),(122,8),(125,8)],14)
        m.turn(LINEN if i else CORD,(x,y),[(101,6),(104,7),(119,7),(122,6)],14)
    m.box(SACK,(-17,-28,100),(24,18,4.1),.56)
    for i in range(2):
        _timber(m,(-29,-34+5*i,104),(-7,-34+5*i,103),5,4,mat=RED,edge=.54,tip=.42)
    m.line(CEDAR,[(33,-27,100),(91,-27,105)],3.21,10)
    m.line(WOOD,[(87,-40,106),(87,-15,106)],8.26,14)
    m.line(IRON,[(87,-37,106),(87,-33,106)],8.73,14)
