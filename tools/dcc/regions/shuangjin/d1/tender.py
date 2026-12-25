"""A shallow harbour tender on transverse horses in the net loft.

One side has its waterproofing. The other still shows the new frames
and three courses of replacement boards reaching up from the bottom.
"""
from math import cos, sin

from mathutils import Vector

from build_shuangjin_doors_props import BRASS, CORD, IRON, LINEN, SIDES, WOOD
from .quay_freight import FRESH_CUT, _binding, _timber
from .shipyard_stocks import CEDAR, RED, _run
from .stocks_lifting import INDIGO


def _mould(station,v,d=0):
    s = station/8
    bow = max(0,s)
    beam = 67 - 19*s*s - 34*bow**3
    keel = 63 + 13*s*s + 6*bow**4
    sheer = 137 + 16*s*s + 28*bow**3
    # The transom is plumb for fitting the sweep. The stem leans
    # forward, bringing the two upper rails together at the eye.
    t = v*1.25
    return Vector((227*s+27*bow**3*v*v,
                   beam*sin(t)/sin(1.25)+d*sin(t),
                   keel+(sheer-keel)*(1-cos(t))/(1-cos(1.25))-d*cos(t)))


def _boards(m):
    def strake(left,right,low,high,inside,outside,mat):
        profile = ((low,inside),(low,outside-.55),(low+.004,outside),
                   (high-.004,outside),(high,outside-.55),(high,inside))
        _run(m,mat,[[_mould(i,v,r) for v,r in profile]
                    for i in range(left,right+1)],low*25)

    for side in SIDES:
        for j in range(8):
            a,b = sorted(((j+.007)*side/8,(j+.993)*side/8))
            mat = (WOOD,CEDAR,FRESH_CUT,CEDAR,WOOD,INDIGO,INDIGO,RED)[j]
            # Leave the opening towards the passage so the adze cuts
            # and pegs can be seen from the opposite work table.
            stretches = [(-8,8)] if side==-1 or j<3 else [(-8,-min(j,6)),(min(j-1,6),8)]
            for l,r in stretches:
                strake(l,r,a,b,-.45,3.8,mat)
                for i in range(l,r+1):
                    if i not in (l,r) and (i+j)%2:
                        continue
                    p = (a+b)*.5
                    m.line(IRON if j<5 else BRASS,[_mould(i,p,1),_mould(i,p,4.26)],1.23,6)
        a,b = sorted((side*.66,side*.69))
        strake(-8,8,a,b,-10,-5,CEDAR)
        for l,r in ([(-8,8)] if side==-1 else [(-8,-6),(6,8)]):
            a,b = sorted((side*.785,side*.80))
            strake(l,r,a,b,2,5,LINEN)
        a,b = sorted((side*.97,side*1.014))
        strake(-8,8,a,b,-9,5.3,WOOD)
        for i in range(-7,8,2):
            m.line(BRASS,[_mould(i,.992*side,4),_mould(i,.992*side,5.65)],1.17,6)


def _end(m, side):
    # Sweep eight short planks up the rake. Cut each across the hull
    # with two separate sections so its end grain follows the sides.
    def edge(t):
        x,y,z = _mould(side*8,t)
        y = max(y,3.4)
        return [(x+a,b*y,z) for a,b in ((-3,-1),(3,-1),(3,1),(-3,1))]
    for i in range(8):
        mat = (CEDAR,FRESH_CUT,WOOD,CEDAR,WOOD,INDIGO,INDIGO,RED)[i]
        m.loft(mat,[edge((i+u)/8) for u in (.004,.5,.996)])
    x,y,z = _mould(side*8,1)
    m.box(WOOD,(x,0,z),(12,2*y+9,7),.9)
    if side < 0:
        # Sculling crutch and grip, with the sweep resting inboard.
        for d in SIDES:
            m.line(IRON,[(x-2,12*d,z),(x-4,16*d,z+22)],3.3,12)
            m.line(BRASS,[(x-4,15.6*d,z+18),(x-4,16*d,z+23)],3.6,12)
        m.line(CEDAR,[(x-22,1,z+9),(3,0,114)],(6,4),12)
        _timber(m,(0,0,114),(89,0,98),5.3,19,mat=FRESH_CUT,tip=1.4)
        m.line(INDIGO,[(x-14,1,z+7),(x+15,1,z+1.9)],6.2,12)
    else:
        m.line(WOOD,[(x-11,0,z-22),(x+9,0,z+22)],(7.4,6.1),14)
        m.line(RED,[(x+4,0,z+9),(x+8,0,z+20)],7,14)
        for hand in SIDES:
            start = _mould(7.49,hand*.73,1)
            axis = Vector((.32,hand,0))
            for a,b,r,mat in ((0,5,10,WOOD),(4,6,8,LINEN),(5.7,7,5,IRON),(6.7,7.3,1.7,BRASS)):
                m.line(mat,[start+a*axis,start+b*axis],r,20)


def _cradle(m, i):
    x,_,z = _mould(i,0)
    m.box(WOOD,(x,0,6),(24,164,12),1.1)
    m.box(WOOD,(x,0,20),(21,142,16),1.05)
    m.box(FRESH_CUT,(x,0,14+(z-16)*.5),(20,56,z-42))
    m.block((x,0,13.5),(24,164,27))
    m.block((x,0,36),(20,54,23))
    for side in SIDES:
        a = (x,side*66,22)
        b = _mould(i,side*.567,1)
        _timber(m,a,b,13,13,across=(1,0,0))
        _timber(m,(x,side*72,28),(x,side*39,29),5.7,14,tip=.23,across=(1,0,0))
        m.box(IRON,(x,side*76,18),(20,4,19),.47)
        m.block((x,side*54,(b.z+21)*.5),(14,29,b.z-21))
        for n in (-6,6):
            m.line(BRASS,[(x+n,side*75,21),(x+n,side*79,21)],1.72,8)


def _stern(m):
    """A plaited rubbing piece and a spare stern line at the transom."""
    # Match the narrow cream stripe on both quarters.
    z = _mould(-8,.792).z
    y = _mould(-8,.792).y
    m.box(LINEN,(-230,0,z),(2.6,2*y+2,2.4),.2)
    for hand in SIDES:
        for i in (3,5,7):
            _,y,z = _mould(-8,(i+.5)/8)
            m.line(BRASS,[(-229,hand*(y-5),z),(-231,hand*(y-5),z)],1.2,8)
    m.line(FRESH_CUT,[(-230,0,108),(-234,0,108)],17,24)
    m.line(INDIGO,[(-233,0,108),(-235,0,108)],14.7,24)
    # White inlaid chevrons over the plank seam.
    for j in (-1,6):
        m.line(LINEN,[(-235,yy,108+j+dz) for yy,dz in
                     ((-10,0),(-5,-3),(0,0),(5,-3),(10,0))],1.49,7)
    for s in SIDES:
        yy = 31*s
        _binding(m,[(-222,yy,152),(-224,yy,158),(-232,yy,158),
                    (-237,yy,150),(-238,yy,131),(-237,yy,123)],1.6)
        m.line(CORD,[(-237,yy,k) for k in (93,97,103,119,123,129)],(2,4,6,6,4,2),10)
        for j in range(4):
            a = 103+j*5
            m.line(LINEN if j==2 else CORD,[(-237,yy,a-1.8),(-237,yy,a+1.8)],6.56,10)
        # A pair of bronze staples holds the fender, clear of the sculling rest.
        m.line(BRASS,[(-228,yy-3,145),(-239,yy-3,145),(-240,yy+3,145),
                      (-228,yy+3,145)],1.2,8)
        m.block((-236,yy,110),(11,11,33))
    m.block((-233,0,108),(6,32,32))


def _tools(m):
    # A caulking mallet and the wedge for spreading the seam sit across
    # the last bench. The overlap with the seat is less than two millimetres.
    m.line(FRESH_CUT,[(81,-38,113.6),(81,-3,117.4)],(2.5,2),10)
    m.line(CEDAR,[(x,-3,117.51) for x in (71,74,80,87,90)],(6.1,6.2,5.4,6.2,6.1),12)
    for x in (74,86):
        m.line(IRON,[(x-1,-3,117.51),(x+1,-3,117.51)],6.31,12)
    m.line(WOOD,[(90,14,114.1),(90,31,114.1)],2.73,10)
    m.line(BRASS,[(90,15,114.1),(90,18,114.1)],2.88,10)
    _timber(m,(90,16,114.1),(90,3,112.3),3.8,4.9,mat=IRON,tip=.35,across=(1,0,0))
    m.block((81,-4,117),(19,12,11))


def skiff(m):
    for i in range(-7,8):
        section = ((-4,-6),(4,-6),(4,.35),(-4,.35))
        rows = [[_mould(i+x/28.375,j/11,d) for x,d in section]
                for j in range(-11,12)]
        _run(m, FRESH_CUT if i%3 else CEDAR, rows, i)
    for low,high,w,mat in ((-18,-3,8,WOOD),(2,11,9,CEDAR)):
        _run(m,mat,[[_mould(i,0)+Vector((0,y,z)) for y,z in
                     ((-w,low),(w,low),(w,high),(-w,high))]
                    for i in range(-8,9)],low)
    _boards(m)
    for side in SIDES:
        _end(m,side)
        _cradle(m,5*side)
    for x in (-142,85):
        m.box(CEDAR,(x,0,109),(28,104,5))
        for s in SIDES:
            m.turn(BRASS,(x,44*s),[(111,1.5),(112,1.75)],8)
    _stern(m)
    _tools(m)
    # Separate boxes following the narrowing stem and hollow belly.
    for i in range(-8,8,2):
        x,y,z = _mould(i+1,1)
        section = _mould(i+1,0).z
        for a,b in ((0,.43),(.43,1)):
            w = _mould(i+1,.55 if a==0 else 1).y
            m.block((x*.5+(i+1)*14.1875,0,section+(a+b)*.5*(z-section)),
                    (59,2*w+2,(b-a)*(z-section)))
    m.block((-233,0,163),(32,36,25))
    m.block((248,0,170),(24,38,52))
