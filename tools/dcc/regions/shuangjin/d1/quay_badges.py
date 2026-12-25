"""Carved, double-sided trade signs for views along the rope walks.

Cut the two reliefs on the bench, in XZ, then turn the whole sign
across the lane. The clevis at the top and the short end at the foot
let each house replace its mark without changing the projecting arm.
"""
from math import cos, pi, sin, tau

from mathutils import Vector

from build_shuangjin_doors_props import BRASS, IRON, LINEN, SIDES, WOOD
from .quay_awnings import iron_shoe
from .quay_freight import FRESH_CUT, _binding, _rim, _timber
from .shipyard_stocks import CEDAR, RED
from .stocks_lifting import INDIGO, _axis


def _pierce(m, mat, contour, centre, depth):
    """Cut out the silhouette rather than painting the sign's flat face."""
    area = sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(contour,contour[1:]+contour[:1]))
    points = contour if area<0 else contour[::-1]
    m.loft(mat,[[(x,centre+t,z) for x,z in points] for t in (-depth/2,depth/2)])


def _turn(m, mark, x, y, z):
    first, hit = len(m.vertices), len(m.blocks)
    mark(m)
    def upright(a,b,c):
        return x+b,y-a,z+c
    for i in range(first,len(m.vertices)):
        m.vertices[i] = Vector(upright(*m.vertices[i]))
    for i in range(hit,len(m.blocks)):
        p,(w,d,h) = m.blocks[i]
        m.blocks[i] = (upright(*p),(d,w,h))


def _arm(m, x, y, z):
    iron_shoe(m,x,249,47)
    foot = (x,-20,241)
    tie = (x,-20,259)
    root = (x,-63,291)
    head = (x,-63,z+61)
    _timber(m,foot,root,10,6.6,across=(1,0,0))
    _timber(m,tie,(x,-63,280),9,6.7,mat=FRESH_CUT,across=(1,0,0))
    _timber(m,(x,-63,276),head,10,9,mat=CEDAR,across=(1,0,0))
    _timber(m,(x,-63,296),(x,-87,z+55),7,8,across=(1,0,0))
    _axis(m,foot,root,6.7,3)
    m.block((x,-63,(z+337)*.5),(9,10,z+61-276))
    m.line(WOOD,[(x,-57,z+56),(x,y-51,z+56)],5.25,14)
    m.block((x,(y-108)*.5,z+56),(10,-y-6,10))
    for u in (-62,y-44):
        m.line(RED,[(x,u-4,z+56),(x,u+4,z+56)],5.86,14)
        m.line(BRASS,[(x,u-1,z+56),(x,u+1,z+56)],6.23,14)
    for t in (283,296,z+56):
        m.line(IRON,[(x-5.8,-63,t),(x+5.8,-63,t)],2.7,10)
        m.line(BRASS,[(x-6.9,-63,t),(x+6.9,-63,t)],1.53,8)
    for hand in SIDES:
        a = y+hand*22
        _binding(m,[(x-1,a,z+30),(x-3,a-1,z+40),(x-6,a-1,z+54),
                    (x-5,a,z+60),(x,a,z+62),(x+5,a,z+60),
                    (x+6,a+1,z+54),(x+3,a+1,z+40),(x+1,a,z+30)],1.54)
        m.turn(RED,(x,a),[(z+40,4.22),(z+43,4.4),(z+45,5.17)],10)


def _coin(m, finish, sides=48):
    m.line(WOOD,[(0,-3.6,0),(0,3.6,0)],39.5,sides)
    _rim(m,CEDAR,(0,0,0),[(36,-4),(38,-5.4),(40,-5.4),(41,-4),
                             (41,4),(40,5.4),(38,5.4),(36,4)],sides)
    for s in SIDES:
        m.line(finish,[(0,s*3.4,0),(0,s*4.08,0)],37.5,sides)
        _rim(m,BRASS,(0,s*4.25,0),[(34,-.47),(35.52,-.59),(35.52,.59),(34,.47)],sides)
        for i in range(12):
            a = tau*(i+.5)/12
            x,z = 39*cos(a),39*sin(a)
            m.line(BRASS,[(x,s*4.7,z),(x,s*6,z)],1.22,8)
    m.block((0,0,0),(61,9,61))
    m.block((0,0,0),(76,9,38))
    m.block((0,0,0),(38,9,78))


def _sail(m):
    _coin(m,INDIGO)
    for s in SIDES:
        # Main, dipping prow, reed battens and two curls of the wake.
        _pierce(m,BRASS,[(-27,-6),(-18,-10),(11,-9),(27,-4),(20,-13),
                         (10,-17),(-12,-17),(-21,-14)],s*4.74,2)
        _pierce(m,LINEN,[(-17,-4),(-11,6),(-14,17),(4,25),(6,-2)],s*4.6,2.1)
        _pierce(m,FRESH_CUT,[(11,-2),(9,17),(22,7),(25,-1)],s*4.74,2)
        m.line(RED,[(-2,s*5.12,-11),(-4,s*5.12,26)],1.39,10)
        for j in range(3):
            z = 1+j*6
            m.line(CEDAR,[(-13,s*5.78,z),(6,s*5.78,z+2+j)],.79,7)
        for j in range(2):
            m.line(LINEN,[(x,s*4.25,-21.5-4*j+1.37*sin(x*.36+j))
                          for x in range(-17+5*j,19-5*j,2)],1.08,8)


def _carp(m):
    _coin(m,RED,32)
    for s in SIDES:
        _pierce(m,LINEN,[(-17,0),(-8,8),(1,12),(13,10),(22,4),
                          (26,-1),(13,-7),(3,-9),(-7,-6)],s*4.85,2.07)
        _pierce(m,FRESH_CUT,[(-14,0),(-23,11),(-27,12),(-24,2),(-29,-9),
                             (-24,-10),(-17,-4)],s*4.78,2.36)
        for contour in [[(-7,8),(-11,16),(-1,17),(7,11)],
                        [(8,-6),(2,-15),(-6,-15),(-1,-7)]]:
            _pierce(m,BRASS,contour,s*4.7,1.9)
        m.line(IRON,[(16,s*5.4,2),(16,s*6.61,2)],2.95,14)
        m.line(BRASS,[(16,s*6.6,2),(16,s*6.95,2)],1.53,10)
        m.line(CEDAR,[(11,s*5.81,9),(8,s*5.81,5),(7,s*5.81,1),
                      (8,s*5.81,-4),(11,s*5.81,-7)],.94,7)
        for i in range(3):
            for j in range(i+1):
                a,b = i*5-9,j*5-2.5*i+1
                m.line(BRASS,[(a+1.6*cos(u*pi/6),s*6,b+2*sin(u*pi/6))
                              for u in range(-3,4)],.54,6)
        m.line(LINEN,[(x,s*4.28,-19+1.67*cos(x*.34)) for x in range(-21,22,2)],1.3,8)
        m.line(LINEN,[(x,s*4.28,-24+1.67*cos(x*.34)) for x in range(-16,17,2)],.96,8)


def _coil(m):
    _coin(m,INDIGO,12)
    for hand in SIDES:
        # Three lobes threaded through the central eye. Raise the
        # upper strand at each crossing and seat the other in the bed.
        path = []
        for j in range(151):
            t = j*tau/150
            x = 9*sin(t)+18*sin(2*t)
            z = 9*cos(t)-18*cos(2*t)
            path.append((x,hand*(6.9+3.35*sin(3*t)),z))
        _binding(m,path,2.45,9)
        m.line(RED,[(0,hand*4,0),(0,hand*5.57,0)],6.35,16)
        m.line(BRASS,[(0,hand*5.28,0),(0,hand*6.25,0)],3,10)


def _abacus(m):
    # Pierced slots, eight rods and the beads left midway through a tally.
    for hand in SIDES:
        m.box(CEDAR,(hand*34,0,2),(6,11,67),1)
        m.box(WOOD,(0,0,2+hand*29),(73,10,8),1)
        m.block((hand*34,0,2),(6,10,66))
        m.block((0,0,2+hand*29),(72,10,8))
        for x in (-30,30):
            m.line(BRASS,[(x,-5.4,hand*29+2),(x,5.4,hand*29+2)],2.1,10)
    m.box(RED,(0,0,11),(64,8,4),.7)
    for j,k in enumerate((0,0,2,4,1,0,3,2)):
        x = (j-3.5)*7.54
        m.line(FRESH_CUT,[(x,0,-25),(x,0,29)],1.12,9)
        for i in range(6):
            z = 17+4.71*(i-4)+(1.95 if j in (0,1,5,7) else 0) if i>=4 else -19+5.1*i+9.6*(i>=4-k)
            mat = BRASS if j in (1,6) else IRON if i%2 else RED
            m.turn(mat,(x,0),[(z-2.35,1.5),(z-.82,3.45),(z+.72,3.45),(z+2.35,1.53)],10)
    m.block((0,0,2),(62,6,51))


def badge(m):
    index = m.number-4
    x,y,z = -187.25, -116, (267,278,283,269)[index]
    _arm(m,x,y,z)
    _turn(m,(_sail,_carp,_coil,_abacus)[index],x,y,z)
