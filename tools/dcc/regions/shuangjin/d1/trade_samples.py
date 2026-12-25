"""Shipbuilder's sample, tea grades and a packer's half-closed case."""
from math import cos, sin, tau

from build_shuangjin_doors_props import (
    BRASS, CANVAS, CORD, IRON, LINEN, PAPER, SACK, SIDES, TEA, WOOD, cell,
)
from .quay_freight import FRESH_CUT, _binding, _seal, _timber
from .shipyard_stocks import CEDAR, RED, _run
from .stocks_lifting import INDIGO
from .stocks_work import _curl
from .trade_shelves import board
from .wharf_cloth import bolt


def _miniature(m,x,y):
    """The builder's model of the ship on stocks. Plank it up in six runs."""
    def rail(t,level):
        breadth = (15-7.2*t*t-.91*t**5)*(.45+.55*level)
        return x+51*t,y+breadth,108.7+19*level+(7.5+4*level)*t*t+1.61*t**5
    def timber(t,alt,side):
        a,b,c = rail(t,alt)
        return a, y+(b-y)*side, c
    for k in range(6):
        sections = []
        for j in range(23):
            t = (j-11)/11
            foot,top = k/6,(k+1)/6
            corners = [timber(t,h,s) for h,s in ((foot,-1),(foot,1),(top,1),(top,-1))]
            sections.append([(a,b,c+(.22 if i<2 and k else 0)) for i,(a,b,c) in enumerate(corners)])
        _run(m,(WOOD,FRESH_CUT,CEDAR,RED,INDIGO,FRESH_CUT)[k],sections,k)
    m.line(WOOD,[timber(j/11,0,0) for j in range(-11,12)],1.67,7)
    # A concealed dark spline between the courses closes the caulking
    # grooves without losing their fine shadow.
    for k in range(1,6):
        sections = []
        for j in range(-11,12):
            a,b,c = timber(j/11,k/6,1)
            w = b-y-.48
            sections.append([(a,y+sign*w,c+dz) for sign,dz in
                             ((-1,-.41),(1,-.41),(1,.63),(-1,.63))])
        _run(m,WOOD,sections,k)
    for s in SIDES:
        m.line(WOOD,[timber(j/11,1,s) for j in range(-11,12)],1.21,8)
        m.line(BRASS,[timber(j/11,5/6,s) for j in range(-11,12)],.54,6)
        for k in range(-4,5):
            a,b,c = timber(.2*k,.994,s*.86)
            m.line(CEDAR,[(a,b,c-.45),(a,b,c+4.35)],.71,8)
        m.line(WOOD,[(a,b,c+4) for a,b,c in
                     (timber(.2*k,1,s*.86) for k in range(-4,5))],.68,7)
        a,b,c = timber(.88,.754,s)
        m.line(LINEN,[(a,b-s,c),(a,b+1.8*s,c)],2.87,14)
        m.line(IRON,[(a,b+1.62*s,c),(a,b+2*s,c)],1.71,10)
        m.line(RED,[(x+s*50,y,117),(x+s*53,y,142+s*2)],1.9,8)
    for a in (-43,-34,-25):
        m.box(WOOD,(x+a,y,134.5),(1.86,14,8),.4)
    for sign in SIDES:
        m.box(INDIGO,(x-34,y+6.34*sign,134.6),(19,1.6,7.5),.29)
        for k in range(4):
            m.box(LINEN,(x-40+4*k,y+7.1*sign,135),(2.5,.7,3.6),.18)
    m.box(CEDAR,(x-34,y,139.7),(25,19,2.87),.85)
    # A fan of thin bamboo slats, rigid like the model itself.
    m.line(CEDAR,[(x,y,126),(x-3,y,202)],(1.74,.94),10)
    m.turn(RED,(x-3,y),[(198,.86),(200,2.46),(202,1.8),(205,.31)],10)
    def sail(u,v):
        return x-12-12*v+(39+7*v)*u,y-2.46-1.65*sin(tau*u*.5),145+37*v+9*u*v
    bolt(m,(12,12),sail,lambda i,j:INDIGO if i in (0,11) else SACK,gauge=.69)
    for j in range(7):
        m.line(FRESH_CUT,[sail(k/8,j/6) for k in range(9)],.85,7)
    for s in SIDES:
        _binding(m,[(x-3,y,198),(x+49*s,y,139)],.42,5)
    for side in (0,1):
        _binding(m,[(x-3,y,198),sail(side,1),sail(side,0),(x,y,133)],.45,5)
    for dx in (-24,24):
        m.box(WOOD,(x+dx,y,97),(9,34,6),1)
        for s in SIDES:
            _timber(m,(x+dx,y+s*14,99),(x+dx,y+s*6,114),4,5)
    m.block((x,y,120),(102,26,29))
    m.block((x-1,y,167),(45,6,53))


def builder(m):
    x = board(m,1)
    _miniature(m,x,-73)
    # A spokeshave and three curls left below the sample.
    m.line(CEDAR,[(x-13,-94,96),(x+28,-96,96)],2.22,11)
    m.box(IRON,(x+8,-95,97.1),(14,8,6.2),.83)
    m.box(FRESH_CUT,(x+8,-95,100),(9,7,3.37),.42)
    for j in range(3):
        _curl(m,x-36-6*j,-94+2*j,94,3.27-.34*j,.376*j)


def _tea_caddy(m,x,y,r,h,tint):
    m.turn(tint,(x,y),[(94,r-.9),(96,r),(94+h-3,r),
                       (94+h-1,r-.5),(94+h,r*.9)],20)
    for z in (98,94+h-6):
        m.turn(BRASS,(x,y),[(z-1,r-.15),(z,r+.57),(z+1.68,r+.48),(z+2.1,r-.39)],20)
    m.turn(CEDAR,(x,y),[(94+h-1,r-.4),(94+h,r+1),(94+h+3,r+.5),
                         (94+h+4,r-2)],20)
    for j,(rad,d) in enumerate(((4.3,2),(3.64,4))):
        m.turn(BRASS,(x,y),[(97+h+j*1.6,rad),(97+h+j*1.6+d,rad-.54)],12)
    # A paper tally wraps round the canister. A fine border, rank bars
    # and a square vermilion seal distinguish the three consignments.
    def tally(u,v):
        angle = (u-.5)*.78
        return x+(r+.27)*sin(angle),y-(r+.27)*cos(angle),93+h*(.76-.54*v)
    def print_mark(i,j):
        if i in (1,10) or j in (1,18):
            return RED
        if 4<=i<8 and 13<=j<17:
            return RED
        if i in (4,7) and j in (4,6,8,10) and j < 12-2*(r%4):
            return IRON
        return PAPER
    bolt(m,(12,20),tally,print_mark,gauge=.72)
    m.block((x,y,94+h/2),(r*1.85,r*1.85,h))


def tea(m):
    x = board(m,-1)
    _tea_caddy(m,x-42,-76,16,46,INDIGO)
    _tea_caddy(m,x-11,-70,13,33,RED)
    _tea_caddy(m,x+15,-70,11,37,WOOD)
    # An open basket of leaves and a pale scoop across the top.
    a,y = x+44,-77
    m.turn(SACK,(a,y),[(94,13),(96,14),(115,17.5),(117,17.8),
                        (117,16.7),(100,13.3)],24)
    m.turn(TEA,(a,y),[(107,14.7),(114,16.27),(116,11.71),(118,3.9)],24)
    for j in (96,114,116):
        r = 14.36 if j<108 else 17.7
        m.line(CORD,[(a+r*cos(tau*i/32),y+r*sin(tau*i/32),j)
                     for i in range(33)],1.18,7)
    _timber(m,(a-4,y,116),(a+18,y+7,128),5.97,3,mat=FRESH_CUT,edge=.74,tip=.59)
    m.block((a,y,105),(31,30,22))
    for i in range(3):
        a = x+4+(i-1)*18
        m.turn(LINEN,(a,-92),[(94,3.25),(95,3.24),(96,4.14),(100,6.73),
                              (101,6.75),(101,6.17),(99,5.37),(96.5,3.13)],18)
        m.turn(TEA if i!=1 else cell(3),(a,-92),[(97,3.92),(99,5.56),(100,4.15)],16)


def depot(m):
    """Open packing case with its lid pegged up for the inspector."""
    x = board(m,1)
    m.box(WOOD,(x,-76,96),(106,40,4),.82)
    for i in range(3):
        z = 103+i*9.82
        for s in SIDES:
            m.box(FRESH_CUT if i==1 else CEDAR,(x,-76+s*18,z),(103,4,9.68),.62)
            m.box(WOOD,(x+s*50,-76,z),(4,37,9.77),.6)
    for j in range(8):
        m.box(WOOD if j%3 else FRESH_CUT,(x+(j-3.5)*12.95,-56,146),(12.8,4,39),.69)
    for s in SIDES:
        a = x+38*s
        m.box(IRON,(a,-58,134),(5.81,3.1,59),.41)
        m.box(IRON,(a,-96,112),(6.74,2.8,35),.52)
        m.box(BRASS,(a,-96.75,127),(8.14,3.3,7),.64)
        _timber(m,(x+s*47,-90,123),(x+s*47,-58,157),4,3,mat=WOOD)
        for z in (101,120,128):
            m.line(BRASS,[(a,-95,z),(a,-99,z)],1.25,9)
    for i in range(3):
        a = x+29*(i-1)
        z = 141-5*i
        m.box((SACK,CANVAS,INDIGO)[i],(a,-76,(z+98)/2),(28,31,z-97.6),4)
        _binding(m,[(a,-89,111),(a,-92,z-5),(a,-89,z+.7),(a,-63,z+.7),
                    (a,-60,z-4),(a,-62,128),(a,-66,117)],1.31)
    _seal(m,x-6,-96,115,-1)
    m.block((x,-76,117),(105,40,46))
    m.block((x,-56,144),(105,5,40))
