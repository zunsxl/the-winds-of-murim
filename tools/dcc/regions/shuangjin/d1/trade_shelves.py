"""The small hinged boards at Twin-Ford, outside the clear opening.

The shelf has three lapped planks on a central knee. Two removable
stays let the shopkeeper take it in when closing the shutters.
"""
from math import cos, sin, tau

from build_shuangjin_doors_props import (
    BRASS, CANVAS, CORD, IRON, LINEN, PAPER, SACK, SIDES, WOOD,
)
from .quay_awnings import RUSSET, iron_shoe
from .quay_freight import FRESH_CUT, _binding, _timber
from .shipyard_stocks import CEDAR, RED
from .stocks_lifting import INDIGO
from .stocks_work import OILSKIN
from .wharf_cloth import bolt


def board(m,hand):
    """Board centre at (±206,−78,94). The joints bear on a full stretcher."""
    x,p = hand*206, hand*187.25
    # Stop below the serving ledge at 93 cm on the arcade side.
    iron_shoe(m,p,63,57)
    _timber(m,(p,-19,48),(p,-86,82),10,6.9,mat=CEDAR,across=(1,0,0))
    _timber(m,(p,-20,84),(p,-99,84),10,6.9,across=(1,0,0))
    _timber(m,(x-59,-68,85),(x+59,-68,85),10,11)
    m.block((p,-57,84),(6.8,76,9))
    m.block((p,-46,64),(6.8,39,24))
    m.block((x,-68,85),(117,11,10))
    for j in range(3):
        m.box(WOOD if j!=1 else FRESH_CUT,(x,-62-16*j,91.6),(130,15.9,4.8),.71)
    for sign in SIDES:
        a = x+sign*54
        _timber(m,(a,-57,86),(a,-101,86),8,8,mat=CEDAR,across=(1,0,0))
        m.line(IRON,[(a,-99,86),(a,-103,86)],2,10)
        for y in (-62,-94):
            m.turn(BRASS,(a,y),[(93.45,1.39),(94.27,1.3)],9)
        _timber(m,(p,-55,68),(a,-67,84),5,5,mat=WOOD,edge=.65)
        m.block((a,-79,86),(8,44,8))
    m.block((x,-78,91.5),(130,48,5))
    return x


def _slip(m,x,y,z,hand):
    """A curling customer docket with two printed weights and a red chop."""
    def paper(u,v):
        slope = (max(0,v-.56)/.44)**2
        return x+21*(u-.5)+hand*v*3,y-2-30*v+5*slope,z+.32+.67*u-7*slope

    def stock(i,j):
        if i in (1,3,5,7) and 1<=j<=3+(i%3) and (i,j)!=(5,3):
            return IRON
        if 1<=i<=2 and 5<=j<=6:
            return RED
        return PAPER
    bolt(m,(10,11),paper,stock,gauge=.39)
    m.line(WOOD,[(x-10,y-5,z+.6),(x+13,y-8,z+1.29)],1.36,9)
    m.line(BRASS,[(x-8,y-5.2,z+.61),(x-6,y-5.46,z+.63)],1.53,9)


def _brush(m,x,y,z,i):
    dx = (5,-6,4,-8)[i]
    dy = (4,2,-6,-4)[i]
    height = (39,36,30,32)[i]
    def point(k):
        return x+dx*k/height,y+dy*k/height,z+k
    m.line(FRESH_CUT if i%2 else RED,[point(3),point(height-5)],.92,9)
    m.line(BRASS,[point(height-6),point(height-4)],1.32,9)
    m.line(IRON,[point(height-4),point(height-1),point(height+3)],(1.17,1.34,.15),9)


def _brushpot(m,x,y,z):
    m.turn(CEDAR,(x,y),[(z,6.82),(z+1,7.2),(z+16,7.64),(z+18,7.4),
                         (z+18,6.51),(z+15,6.29),(z+3,6.21)],18)
    for h in (3,15):
        m.turn(BRASS,(x,y),[(z+h,7.7),(z+h+1.5,7.72)],18)
    for i in range(4):
        _brush(m,x,y,z,i)


def _tallybox(m,x,y,z):
    m.box(WOOD,(x,y,z+2),(47,26,4),.81)
    for s in SIDES:
        m.box(FRESH_CUT,(x,y+s*11,z+9),(46,4,17),.6)
        m.box(CEDAR,(x+s*21,y,z+9),(4,22,17),.68)
        m.line(IRON,[(x+s*18,y-12,z+10),(x+s*18,y-14,z+10)],1.26,9)
    for i in range(7):
        a = x+(i-3)*5.34
        high = z+30+(i*7)%10
        _timber(m,(a,y, z+3),(a+1,y-7,high),4.65,2.65,mat=FRESH_CUT,edge=.43)
        for j in range(1+i%3):
            h = 2+1.8*j
            front = y-8.2+7*h/(high-z-3)
            m.line(RED if i==2 else IRON,[(a-.67,front,high-h),
                                          (a+2.6,front,high-h)],.49,6)
    for n in range(5):
        _binding(m,[(x-15,y+2*n-2,z+6),(x-6,y-1,z+19+n),
                    (x+7,y+n*.31,z+15+n),(x+14,y+2,z+9)],1.13)
    m.block((x,y,z+12),(47,26,24))


def clerk(m):
    x = board(m,-1)
    _tallybox(m,x-35,-71,94)
    _brushpot(m,x+48,-71,94)
    for j,(w,d,k) in enumerate(((50,34,INDIGO),(47,33,LINEN),(52,31,CANVAS))):
        m.box(k,(x+15,-80,95.47+2.9*j),(w,d,3),.74)
    # Fold two narrow silk ties over the stitched end of the docket.
    for y in (-72,-86):
        m.line(RED,[(x+33,y,95),(x+33,y,102.65),(x+39,y,102.75),
                    (x+41.32,y,102.22),(x+41.23,y,95),(x+38,y,94)],.76,8)
        m.line(BRASS,[(x+33,y,102.44),(x+33,y,103.26)],1.24,8)
    _slip(m,x+14,-77,102.64,1)
    m.turn(IRON,(x+50,-92),[(94,7),(95,8),(98,8),(99,6.7),(98,5.8)],16)
    m.turn(RED,(x+50,-92),[(97.75,4.9),(100,5.66),(101,4.13),(107,2.8),(111,4.7)],12)
    m.box(CEDAR,(x-34,-94,95.9),(43,6,4),.6)
    for j in range(11):
        a=x-51+j*3.29
        m.line(BRASS if j%5==0 else IRON,[(a,-97,95),(a,-96,98.39)],.45,6)
    m.block((x+12,-80,98),(51,33,9))
    m.block((x+48,-71,109),(15,17,30))


def _cone(m,x,y,z,r,fibre):
    m.turn(CEDAR,(x,y),[(z,r),(z+1.9,r),(z+2,r*.29),
                         (z+23,r*.29),(z+24,r),(z+25,r)],18)
    m.turn(fibre,(x,y),[(z+1.95,r*.94),(z+4,r*.97),(z+20,r*.77),
                         (z+23.4,r*.69)],20)
    for i in range(11):
        rad = r*(.99-i*.024)
        m.turn(fibre if i%3 else CORD,(x,y),[(z+3+i*1.72,rad),
                                           (z+4.3+i*1.72,rad-.1)],16)


def loft(m):
    """Samples of canvas, a bound roll, red sewing silk and a spare spool."""
    from .stocks_work import _roll

    x = board(m,-1)
    for j,length in enumerate((75,77,70)):
        m.box((SACK,CANVAS,INDIGO)[j],(x-20,-79,97+5.84*j),(length,39-j,6),1.61)
    _roll(m,x-20,-69,121.24,70,9.31,LINEN)
    _cone(m,x+36,-67,94,9,RED)
    _cone(m,x+52,-84,94,8,LINEN)
    _cone(m,x+28,-91,94,7,INDIGO)
    # Two samples hang at different lengths over one side of the board.
    for j in range(2):
        def point(u,v):
            y,z = ((-81,112),(-90,112),(-97,112),(-101,111),
                   (-103,109),(-104,104),(-104,96),(-105,89),
                   (-104,78),(-107,71-8*j),(-109,62-14*j))[round(v*10)]
            ripple = sin(5*tau*u+v*2)+1.2*cos(2*tau*u-v*4)
            return x-54+34*j+32*u,y+ripple*v**2,z+v**3*2*sin(tau*u)

        def swatch(i,k):
            if i in (1,14) or k==8:
                return LINEN
            if k==7 or j==1 and k==6:
                return RUSSET
            return INDIGO if j==0 else OILSKIN
        bolt(m,(16,10),point,swatch,gauge=.8,free=lambda u,v:max(0,v*2-1))
    m.line(BRASS,[(x-54,-86,112.78),(x+15,-88,112.78)],1.74,10)
    m.block((x-19,-78,103),(77,40,18))
    m.block((x-19,-69,120),(72,18,18))
    m.block((x+41,-79,105),(38,38,25))
