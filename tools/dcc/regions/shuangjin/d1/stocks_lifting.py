"""Shear legs, winding drums and a new rail in the falls above the hold."""

from math import cos, pi, sin, tau

from mathutils import Vector

from build_shuangjin_doors_props import (
    BRASS, CANVAS, CORD, IRON, LINEN, SIDES, WOOD,
)
from .quay_freight import FRESH_CUT, _binding, _block, _timber
from .shipyard_stocks import CEDAR, RED, _run

TOWERS = ((-1,1044),(1,1256))
# Plain indigo between the stem selvedges, above the teahouse emblem.
INDIGO = (2, (.043,.022,.210,.176))


def _axis(m, a, b, width, steps, xwidth=0):
    """Keep diagonal legs close to the wood where they meet the passage."""
    for i in range(steps):
        p,q = (Vector(a).lerp(Vector(b),j/steps) for j in (i,i+1))
        size = [abs(q[k]-p[k])+width for k in range(3)]
        m.block(tuple((p+q)/2), (xwidth or size[0], size[1], size[2]))


def _seize(m, start, end, distance, half, laps, radius=2.25):
    """Square lashing on a raked spar. Wind one line around all the turns."""
    axis = (Vector(end)-Vector(start)).normalized()
    right = Vector((0,1,0)).cross(axis).normalized()
    up = axis.cross(right)
    center = Vector(start)+distance*axis
    path = []
    r = half+radius*.53
    a = half-radius
    for j in range(laps):
        for i,(x,y) in enumerate(((-r,-a),(-a,-r),(a,-r),(r,-a),
                                  (r,a),(a,r),(-a,r),(-r,a))):
            h = (j-laps/2+i/8)*radius*1.87
            path.append(center+x*right+y*up+h*axis)
    path.insert(0,path[0]+right*radius*1.8)
    path.append(path[-1]+right*radius*1.8)
    m.line(CORD,path,radius,7)


def _legs(m, hand, height):
    for side in SIDES:
        # Stagger the two spars on either side of the bearing pin.
        a = Vector((hand*485+side*18,side*510,16))
        b = Vector((hand*357+side*18,-side*40,height+80))
        axis = (b-a).normalized()
        _timber(m,a,b,38,40,edge=2.6,tip=.86)
        _axis(m,a,b,35,13)
        for h,band in ((26,IRON),(85,IRON),(334,RED),((b-a).length-25,IRON)):
            p = a+axis*h
            w = 42-5*h/(b-a).length
            _timber(m,p-axis*9,p+axis*9,w,w+2,mat=band,edge=1.35)
            m.line(BRASS,[p,p+Vector((0,side*(w*.61),0))],3.3,9)
        for h,n in ((122,4),(372,5), ((b-a).length-203,4)):
            _seize(m,a,b,h,19.7-2.6*h/(b-a).length,n)
        # Each raker runs down to a mortise in a toe baulk beyond the drum.
        r = Vector((hand*713,side*510,17))
        s = a.lerp(b, .254 if hand > 0 else .285)
        _timber(m,r,s,23,25,tip=.86,mat=FRESH_CUT,edge=1.58)
        _seize(m,r,s,61,11.8,4,1.88)
        _axis(m,r,s,20,6)
        for x in (hand*741, hand*516, hand*452):
            m.box(IRON,(x,510*side,20),(17,79,16),1.1)
            for offset in (-25,25):
                m.turn(BRASS,(x,510*side+offset),[(26,3),(30,3),(31,2.5)],8)
        _timber(m,r,(hand*535,side*510,27),18,31,mat=FRESH_CUT,tip=.42)
    # A yoked crown projects over the load. The two knees leave enough
    # room outboard for the line from the nearest winding drum.
    x = 357*hand
    tip = hand*251
    _timber(m,(x+hand*84,0,height),(tip-hand*38,0,height),41,36,mat=WOOD)
    _timber(m,(tip,117,height-33),(tip,-221,height-33),38,38,across=(1,0,0))
    for side in SIDES:
        start = (x+side*18+hand*17,side*81,height-178)
        end = (tip,side*98,height-39)
        _timber(m,start,end,24,26,mat=WOOD)
        _seize(m,start,end,49,12.7,4,1.94)
    m.line(IRON,[(x-48,0,height+15),(x+48,0,height+15)],8,12)
    for side in SIDES:
        m.line(BRASS,[(x+side*43,0,height+15),(x+side*51,0,height+15)],9.8,12)
    _seize(m,(x,0,height),(tip,0,height),58,20,5)
    for y in (-164,-87,73):
        m.box(IRON,(tip,y,height-33),(42,13,44),1.24)
        for side in SIDES:
            m.line(BRASS,[(tip+side*17,y,height-33),(tip+side*22,y,height-33)],3.2,10)
    # Tie the crowns athwartships below the head pin. A dark band and
    # pale wrapping make the joint visible above the rooftops.
    for j in range(7):
        z = height-20+5.1*j
        m.line(CORD,[(x+a,b,z) for a,b in ((-32,-17),(-37,-14),(-37,13),(-32,21),
                    (29,22),(37,17),(37,-16),(31,-22),(-28,-22),(-32,-15))],2.77,7)
    m.block((x,0,height),(160,72,51))
    m.block((tip,-50,height-33),(40,335,42))


def _drum(m,x,hand):
    """Spindle along X, alternating handspikes and a laid coil of hemp."""
    y,z = 514,135
    for offset in SIDES:
        xx = x+offset*51
        _timber(m,(xx,y,18),(xx,y,z+24),23,28,edge=1.3)
        _timber(m,(xx+offset*38,y,17),(xx,y,95),15,15,mat=CEDAR)
        m.box(IRON,(xx,y,z),(16,33,28),2.1)
        m.block((xx,y,88),(25,31,139))
    def spindle(mat,r,a,b,n=18):
        m.line(mat,[(x+a,y,z),(x+b,y,z)],r,n)
    spindle(IRON,7.8,-96,96)
    spindle(CEDAR,16,-36,36)
    for side in SIDES:
        spindle(WOOD,24,side*33,side*42)
        spindle(IRON,25.4,side*36,side*39)
        spindle(BRASS,10,side*62,side*71)
        for j in range(2):
            a = hand*.69+side*.18+j*pi/2
            dx = x+side*(78+10*j)
            p = Vector((dx,y,z))
            cross = Vector((0,cos(a),sin(a)))
            _timber(m,p-cross*52,p+cross*52,8,8,across=(1,0,0),mat=FRESH_CUT,edge=1)
            for sign in SIDES:
                m.line(IRON,[p+cross*sign*46,p+cross*sign*51],5.8,9)
    m.line(CORD,[(x-28+56*i/176,y+17.6*cos(i*tau/16),z+17.6*sin(i*tau/16))
                 for i in range(177)],2.56,6)
    m.block((x,y,z),(188,53,52))
    m.block((x,y,z),(189,91,82))


def _hoist(m, hand, height):
    x, y = 251*hand, -122
    upper = height-109
    lower = 734+hand*18
    for z in (lower,upper):
        start = len(m.vertices)
        _block(m,0,z,19)
        for i in range(start,len(m.vertices)):
            a,b,c = m.vertices[i]
            m.vertices[i] = Vector((x-b*1.45,y+a,c))
        for side in SIDES:
            m.line(IRON,[(x+side*13,y,z),(x+side*19,y,z)],6.4,12)
    # Connect both cheek plates of each pulley. Keep the live and
    # returning parts of the purchase distinct where they pass the becket.
    for side in SIDES:
        _timber(m,(x+side*12,y,upper+14),(x+side*14,y,height-45),6,12,mat=IRON)
        _timber(m,(x+side*11,y,lower-10),(x+side*7,y,lower-43),6,13,mat=IRON)
    m.line(IRON,[(x-16,y,lower-42),(x+16,y,lower-42)],4.1,10)
    # Lead from the outer face of the spindle over the fixed sheave and
    # round the moving one. House the fixed end inside the heel of the jib.
    path = [(x+21,525,141), (x,y+13,upper+13)]
    path.extend((x,y+19*cos(pi*i/8),upper+19*sin(pi*i/8)) for i in range(3,9))
    path.extend((x,y+19*cos(pi+pi*i/8),lower+19*sin(pi+pi*i/8)) for i in range(9))
    path.extend(((x,y+19,upper-25),(x,y+22,upper+8),(x,y+26,height-48)))
    _binding(m,path,2.75,7)
    for side in SIDES:
        sx = x+side*63
        rail = _stock(sx)
        m.line(CORD,[(x,y,lower-42),(x+25*side,y-12,lower-76),
                     rail+Vector((0,-17,15)),rail+Vector((0,-17,-11)),
                     rail+Vector((0,-14,-15)),rail+Vector((0,14,-15)),
                     rail+Vector((0,17,-11)),rail+Vector((0,17,15)),
                     (x+25*side,y+12,lower-76),(x,y,lower-42)],3.5,8)
        for k in range(3):
            zz = lower-54-k*4
            w = 8+k*3
            m.line(CORD,[(x+side*w+a,y+b,zz) for a,b in
                         ((-5,0),(-4,-11),(4,-11),(5,0),(4,11),(-4,11),(-5,0))],2.6,7)


def _stock(x):
    return Vector((x,-118+26*(x/565)**2,562+82*(x/565)**2+19*x/565))


def _rail(m):
    profile = ((-14,-14),(14,-14),(16,-12),(16,11),(13,14),
               (-13,14),(-16,11),(-16,-12))
    for mat,offset in ((FRESH_CUT,0),(RED,24)):
        shape = profile if not offset else ((-11,-10),(11,-10),(11,10),(-11,10))
        _run(m,mat,[[_stock(i*48)+Vector((0,y,z+offset)) for y,z in shape]
                    for i in range(-12,13)],12.7)
    for i in range(-6,7):
        p = _stock(i*89)
        m.line(IRON,[p+Vector((0,-13,1)),p+Vector((0,-17,1))],2.9,9)
        if abs(i) in (4,6):
            for j in range(4):
                x = i*89+(j-1.5)*4.2
                m.line(CORD,[_stock(x)+Vector((0,y,z)) for y,z in
                       ((-17,0),(-17,14),(-12,35),(12,35),(17,13),
                        (17,-11),(14,-15),(-14,-15),(-17,-9),(-17,2))],2.38,7)
    for i in range(-6,6):
        p,q = (_stock(k*96) for k in (i,i+1))
        m.block(tuple((p+q)/2+Vector((0,0,9))),(97,36,48+abs(q.z-p.z)))



def _pennant(m, foot, height, length, depth):
    """Pier two's two pale chevrons, sewn into a forked indigo fly.

    Build a folded, closed sheet with both selvages. Only the free end
    and the belly of the cloth move, never the strips tied around the spar.
    """
    a,b,c = foot
    m.line(WOOD,[foot,(a,b,c+height)],(8,4.5),12)
    m.turn(BRASS,(a,b),[(c+height-4,5.2),(c+height+5,8),
                        (c+height+13,6.8),(c+height+26,1.7)],12)
    for j in (0,.5,1):
        z = c+height-depth*j-16
        m.turn(CORD,(a,b),[(z-5,7.7),(z+5,7.7)],10)
    width, rows = 28,10

    def sheet(i,j,side):
        u, v = i/width,j/rows
        cut = u**4*(1-abs(2*v-1))
        wave = .095*(1-abs(v*2-1))*min(1,5*u,2-2*u)
        t = u+wave-.23*cut
        p = 4.2*pi*t+v*.8
        return (a-3-length*t, b+u*(34*sin(p)+20+7*sin(p*2.1))+.5*side,
                c+height-16-depth*v+19*sin(6.7*u+.53*v)*sin(u*pi)-66*t*t
                +7*u*sin(p*1.55))

    sheets = []
    for side in SIDES:
        grid = [m.points(sheet(i,j,side) for i in range(width+1)) for j in range(rows+1)]
        sheets.append(grid)
        for r in grid:
            for i,k in enumerate(r):
                m.weights[k] = (i/width)**1.6*.86
        for j in range(rows):
            for i in range(width):
                points = [(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
                if side > 0:
                    points.reverse()
                mat = (LINEN if i in (0,4,5,9) or j in (0,rows-1)
                       else CANVAS if i == 1 else INDIGO)
                l,t,r,d = mat[1]
                m.face(mat,[grid[y][x] for x,y in points],
                       [(l+(r-l)*x/width,1-t-(d-t)*y/rows) for x,y in points])
    for side in SIDES:
        g = sheets[(side+1)//2]
        rim = g[0]+[row[-1] for row in g[1:]]+g[-1][-2::-1]+[r[0] for r in g[-2::-1]]
        if side < 0:
            back = rim
        else:
            for j in range(len(rim)-1):
                m.face(LINEN,[back[j],rim[j],rim[j+1],back[j+1]])


def hoists(m):
    for y in (-510,510):
        m.box(WOOD,(0,y,10),(1540,76,20),1.9)
        m.block((0,y,10),(1539,76,20))
    for hand,height in TOWERS:
        _legs(m,hand,height)
        _drum(m,hand*251,hand)
        _hoist(m,hand,height)
    _rail(m)
    # A long stay resists racking. Brace it behind the top of each spar.
    for side in SIDES:
        _binding(m,[(-338,side*13,1070),(-130,side*15,1105),(42,side*7,1156),
                    (230,side*20,1230),(356,side*9,1280)],3,7)
    _pennant(m,(362,0,1268),281,453,123)
    _pennant(m,(-357,0,1051),174,247,73)
