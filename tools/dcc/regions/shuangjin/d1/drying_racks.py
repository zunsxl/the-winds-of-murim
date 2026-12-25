"""Two nets of different mesh on the south quay.

At the near rail, stretch the header by its individual bridles. The far
one hangs slack with a heavy cork line. Both meshes are knotted from
opposing diagonals and pulled up the sides by their selvedges.
"""
from math import cos, pi, sin, tau

from build_shuangjin_doors_props import BRASS, CORD, IRON, LINEN, SIDES, WOOD
from .quay_freight import FRESH_CUT, _binding, _timber
from .shipyard_stocks import CEDAR, RED
from .stocks_lifting import INDIGO


def diamond_mesh(m, knot, width, height, radius, thread=CORD):
    # Start one diagonal at every even knot on the header, then fill
    # the triangles at the selvages from the outside edge inwards.
    def stitch(i, j, step):
        length = min(height-j, width-i if step == 1 else i)
        if length:
            path = [knot(i+step*n,j+n) for n in range(length+1)]
            m.line(thread,path,radius,5)
    for sign in SIDES:
        for i in range(0,width+1,2):
            stitch(i,0,sign)
        for j in range(2,height,2):
            stitch(0 if sign==1 else width,j,sign)
    for i in (0,width):
        _binding(m,[knot(i,j) for j in range(height+1)],radius*1.83,7)
    for j in (0,height):
        _binding(m,[knot(i,j) for i in range(width+1)],radius*2.15,7)


def cork(m, point, scale, colour):
    x,y,z = point
    def turn(mat, profile):
        m.turn(mat,(x,y),[(z+scale*h,scale*r) for h,r in profile],12)
    turn(FRESH_CUT,((-14,3.7),(-12,5.3),(-8,7.6),(8,7.6),(12,5.3),(14,3.7)))
    turn(colour,((-6,7.8),(2,7.85)))
    turn(LINEN,((4,7.9),(6,7.9)))
    turn(CORD,((10,6.9),(12,6.1)))


def _horse(m, high, hand):
    x = hand*98
    m.box(WOOD,(x,0,6.5),(18,98,13))
    _timber(m,(x,0,9),(x,0,high+22),12,14,mat=CEDAR)
    for s in SIDES:
        _timber(m,(x,s*42,9),(x,0,68),8,8,across=(1,0,0))
        m.line(BRASS,[(x-6.5,s*37,15),(x+6.5,s*37,15)],1.35)
    m.block((x,0,6.5),(18,98,13))
    m.block((x,0,high/2+16),(12,14,high+10))
    m.block((x,0,32),(11,63,39))
    for z in (29,high-13,high+14):
        m.box(IRON,(x,0,z),(13,15,4),.46)
    m.turn(FRESH_CUT,(x,0),[(high+20,6.5),(high+24,7.5),(high+29,5.4)],10)
    m.box(RED,(x,0,high+9),(14,16,5),.55)


def on_rail(m, ragged):
    high = 225 if ragged else 284
    for hand in SIDES:
        _horse(m,high,hand)
    m.line(WOOD,[(-127,0,high),(127,0,high)],7.7,18)
    m.block((0,0,high),(252,15.4,15.4))
    for x in (-117,-111,111,117):
        m.line(IRON,[(x-2,0,high),(x+2,0,high)],8,14)
        m.line(BRASS,[(x-.7,0,high),(x+.7,0,high)],8.36,14)

    width, height = (24,18) if ragged else (24,30)
    depth = 112 if ragged else 186
    sag = 26 if ragged else 10

    def knot(i,j):
        u, v = i/width, j/height
        gather = 1-.09*v-.099*sin(pi*v)
        # Edge lines are drawn up at dissimilar heights. Folds are
        # strongest below the two places where the float line bunches.
        x = (u-.5)*175*gather+7*v*sin(tau*u)
        fold = sin(tau*(u*3.5+.08*v))
        belly = sin(pi*u)
        wave = cos(tau*(v+u))
        y = -2-belly*v*15+v*(fold*13+4*wave)
        drop = depth + 44*belly - (26 if ragged else 10)*u
        z = high-28-v*drop-3*(1-cos(12*pi*u))*(1-v)
        z += belly*(5*wave*v-sag*(1-v)) + (8+11*ragged)*v*cos(tau*(u+.12))
        return x,y,z

    diamond_mesh(m,knot,width,height,1.03,INDIGO if ragged else CORD)
    for i in range(0,width+1,4):
        x,y,z = knot(i,0)
        loop = [(x-2,-1,z),(x-2,-9,high),(x-2,-6,high+7),
                (x,0,high+9),(x+2,6,high+6),(x+2,9,high),
                (x+2,0,z-4),(x-2,-1,z)]
        _binding(m,loop,1.36,6)
        m.turn(CORD,(x,0),[(z+7,4.3),(z+13,3.9)],9)
        cork(m,(x,y,z-2),.8+.1*sin(i),INDIGO if i%8==0 else RED)
    for i in range(0,width+1,3):
        x,y,z = knot(i,height)
        m.turn(IRON if not ragged else FRESH_CUT,(x,y),[(z-6,2.6),(z-4,4.8),
               (z+1,4.2),(z+3,2.9)],8)
    # Two narrow solids follow the body and heavy belly. Leave the
    # gap below each skirt and keep its clear side open.
    m.block((0,-6,high-depth/2-23),(178,28,depth+25))
    m.block((0,-17,high-depth-45),(123,32,44))


def make(m):
    if m.number in (0,1):
        on_rail(m,m.number==1)
    elif m.number == 2:
        from .tender import skiff
        skiff(m)
    else:
        from . import mending_bench
        (mending_bench.bench, mending_bench.reel, mending_bench.frames)[m.number-3](m)
