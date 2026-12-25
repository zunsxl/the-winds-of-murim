"""The harbour crane at freight pier one, dimensions in cm.

The horizontal winding shaft carries a treadwheel on the south cheek and
a ratchet at the far journal. The hauling part leaves the top of the drum,
passes over a fairlead and the sheave at the jib head, returns under the
travelling block and makes fast at the becket. Local X points out to sea.
"""

from math import cos, pi, sin, tau

from mathutils import Vector

from build_shuangjin_doors_props import (
    BRASS, CANVAS, CORD, IRON, LINEN, SACK, SEAM, SIDES, WOOD,
)
from .quay_freight import FRESH_CUT, _axle, _binding, _rim, _seal, _timber
from .shipyard_stocks import CEDAR, RED
from .stocks_lifting import INDIGO, _axis, _seize
from .wharf_cloth import bolt

DRUM = (-149,186)


def _treadwheel(m):
    """Scarfed timber felloes, clenched iron hoops and individual foot pieces."""
    x,z = DRUM
    for side in SIDES:
        y = -192+side*52
        for j in range(8):
            t = j*pi/4+pi/8
            _rim(m, FRESH_CUT if j in (3,6) else WOOD, (x,y,z),
                 [(132,-5),(135,-9),(151,-9),(153,-6),
                  (153,6),(151,9),(135,9),(132,5)],8,t+.002,t+pi/4-.002)
        _rim(m, IRON,(x,y,z),[(151,-6),(154,-6),(155,-5),(155,5),
                              (154,6),(151,6)],64)
        for j in range(8):
            t = j*tau/8

            def spoke(r, h):
                return (x+r*cos(t),y+h*side,z+r*sin(t))

            _timber(m,spoke(16,0),spoke(146,0),17,13,tip=.72)
            m.line(IRON,[spoke(143,8),spoke(143,11)],3.8,10)
            m.line(BRASS,[spoke(143,10),spoke(143,12)],2.65,8)
        _axle(m,WOOD,x,z,[(y+j,r) for j,r in ((-21,28),(-19,31),(-12,31),(-8,34),
                                                (8,34),(12,31),(19,31),(21,28))])
        for a in (-16,16):
            _axle(m,IRON,x,z,[(y+a-3,30),(y+a-2,32),(y+a+2,32),(y+a+3,30)])
    for j in range(32):
        t = j*tau/32
        u,v = x+146*cos(t),z+146*sin(t)
        _timber(m,(u,-237,v),(u,-148,v),21,9,mat=WOOD if j%3 else FRESH_CUT,
                across=(cos(t),0,sin(t)))
    m.block((x,-192,z),(284,118,292))


def _ratchet(m):
    x,z = DRUM
    y = 167
    _axle(m,WOOD,x,z,[(149,72),(152,79),(181,79),(185,74)],36)
    _axle(m,IRON,x,z,[(183,53),(186,52),(186,41),(184,40)],24)
    for i in range(20):
        t = i*tau/20+.02
        _timber(m,(x+75*cos(t),y,z+75*sin(t)),
                (x+88*cos(t+.12),y,z+88*sin(t+.12)),16,25,mat=IRON,tip=.59)
    for j in range(8):
        u,v = x+63*cos(j*pi/4),z+63*sin(j*pi/4)
        m.line(BRASS,[(u,184,v),(u,188,v)],3.25,8)
    # Pivoted pawl on a socket atop the sole. Its nose engages one tooth.
    m.box(WOOD,(-35,y,66),(43,33,85),2.5)
    _timber(m,(-22,y,88),(-85,y,138),19,16,mat=IRON,tip=.83)
    m.line(IRON,[(-36,y-25,99),(-36,y+25,99)],6,12)
    m.block((-106,y,155),(269,44,239))


def _winding(m):
    x,z = DRUM
    for side in SIDES:
        y = side*105
        m.box(WOOD,(x,y,96),(43,35,146),2.4)
        m.box(CEDAR,(x,y,185),(65,40,49),2.7)
        m.box(IRON,(x,y,213),(68,43,10),1.7)
        for j in SIDES:
            end = x+j*94
            _timber(m,(end,y,23),(x+j*9,y,148),19,20)
            m.turn(BRASS,(x+j*23,y),[(214,5),(220,4.7),(221,3.5)],8)
        m.block((x,y,124),(54,38,192))
    _axle(m,WOOD,x,z,[(-277,14),(-274,17),(-28,17),(-24,21),(30,21),(40,17),
                       (212,17),(217,15)],20)
    _axle(m,WOOD,x,z,[(-81,44),(-76,47),(-64,47),(-62,32),(62,32),
                       (64,47),(76,47),(81,44)],32)
    for hand in SIDES:
        for v in (hand*70,hand*138):
            radius = 47 if abs(v)==70 else 17.5
            _axle(m,IRON,x,z,[(v-4,radius-.6),(v-3,radius+1.5),(v+3,radius+1.5),
                               (v+4,radius-.6)],24)
    # The outboard turn rises vertically up the after face.
    count = 15
    m.line(CORD,[(x-34*cos(tau*i/24),-56+i*7.6/24,z+34*sin(tau*i/24))
                 for i in range(count*24+1)],3.94,7)
    m.block((x,0,z),(94,182,94))
    _treadwheel(m)
    _ratchet(m)


def _shoe(m):
    for side in SIDES:
        for v in (105,285):
            y = side*v
            m.box(WOOD,(5,y,14),(710,49,28),2.6)
            m.block((5,y,14),(710,49,28))
            for u in (-310,320):
                m.box(IRON,(u,y,15),(25,51,29),1.45)
                for k in SIDES:
                    m.turn(BRASS,(u,y+k*13),[(28,4.3),(32,4.1),(33,3.6)],8)
        for v in (-304,301):
            m.box(WOOD,(v,side*192,18),(43,190,25),1.4)
    m.box(WOOD,(300,0,17),(44,367,25),1.5)
    m.box(WOOD,(-305,0,15),(46,243,26),2.5)
    for x in (-305,300):
        m.block((x,0,15),(45,550,30))
    # Stays and rear legs on an extended sill, outside the full sweep
    # of the southern wheel. End straps cross the two rear baulks.
    for hand in SIDES:
        m.box(WOOD,(-316,hand*351,14),(75,157,28),2.25)
        m.block((-316,hand*351,14),(75,157,28))
        m.box(IRON,(-316,hand*371,15),(77,16,30),1.5)
        for dx in (-23,23):
            m.turn(BRASS,(-316+dx,hand*371),[(28,3.3),(32,4),(34,3)],8)
    m.box(WOOD,(21,0,20),(64,580,27),2.2)
    m.block((21,0,18),(64,580,32))
    for y in (-205,205):
        _timber(m,(303,y,28),(65,y*.62,313),33,34,tip=.87)
        _axis(m,(303,y,33),(65,y*.62,313),28,7)


def _strap(m,a,b,distance,width,thickness,stock=IRON):
    axis = (b-a).normalized()
    p = a+distance*axis
    _timber(m,p-axis*thickness/2,p+axis*thickness/2,width,width,mat=stock)
    for side in SIDES:
        m.line(BRASS,[p,p+Vector((0,side*(width*.53+2),0))],4.4,10)


def _frame(m):
    for side in SIDES:
        # A splayed pair of raking legs tenoned into the wide cross sill.
        a = Vector((20,side*187,27))
        b = Vector((179,side*45,1054))
        length = (b-a).length
        _timber(m,a,b,51,53,tip=.84,edge=2.5)
        _axis(m,a,b,45,17)
        for h in (36,95,451,length-42):
            _strap(m,a,b,h,57-8*h/length,22,RED if h==451 else IRON)
        for h in (148,391,length-205):
            _seize(m,a,b,h,26.2-4.5*h/length,6,3.25)
        # Two after stays resist the tip load. Tie the heel of the jib
        # into the deck with a separate timber and a rope purchase.
        p = Vector((-314,side*405,25))
        q = Vector((-221,side*48,827))
        _timber(m,p,q,35,34,edge=2.5,tip=.8)
        _axis(m,p,q,29,14)
        for h in (95,697):
            _seize(m,p,q,h,17.3-.0029*h,5,2.44)
        for h in (36,430,763):
            _strap(m,p,q,h,39-.006*h,16)
        # Iron eye straps on the two after shoes. Multiple lines are
        # hauled against opposite sides of the pin above the fulcrum.
        r = Vector((-338,side*387,29))
        s = Vector((149,side*58,1029))
        m.box(IRON,r,(15,31,42),2.3)
        for offset in (-8,8):
            o = Vector((offset,side*8,1))
            _binding(m,[r+o,s+o],3.7)
        m.line(IRON,[(331,side*272,13),(331,side*294,13)],6,10)
        # Knees supporting the under-side of the two long upper baulks.
        c = a.lerp(b,.465)
        d = Vector((666,side*26,1131))
        _timber(m,c,d,33,31,tip=.8,edge=2.1)
        _axis(m,c,d,25,12)
        _seize(m,c,d,79,16,5,2.4)
        _seize(m,c,d,(d-c).length-86,13.6,4,2.35)
        _timber(m,p.lerp(q,.56),a.lerp(b,.58),25,26,tip=.91)
        _axis(m,p.lerp(q,.56),a.lerp(b,.58),24,5)
    for x,z,width in ((65,328,352),(129,720,247),(169,992,180),(-222,793,178)):
        m.line(WOOD,[(x,-width*.5,z),(x,width*.5,z)],18,14)
        for side in SIDES:
            p = side*width/2
            m.line(IRON,[(x,p*.91,z),(x,p,z)],20,12)
            m.line(BRASS,[(x,p,z),(x,p+side*4,z)],12,12)
    _timber(m,(-274,0,752),(846,0,1221),56,54,edge=2.5,tip=.8)
    a,b = Vector((-274,0,752)),Vector((846,0,1221))
    _axis(m,a,b,47,24)
    for t in (.023,.118,.35,.49,.87,.973):
        _strap(m,a,b,(b-a).length*t,61-10*t,21,RED if t in (.35,.973) else IRON)
    for t,turns in ((.081,5),(.393,8),(.826,5),(.939,6)):
        _seize(m,a,b,(b-a).length*t,28.3-5.6*t,turns,2.81)
    # Bright cloth above the pivot is visible from the canal even when
    # the winding wheel is screened by shipping at the pier.
    m.line(WOOD,[(172,0,934),(189,0,1370)],(10,5.5),12)
    m.turn(BRASS,(189,0),[(1365,7),(1373,10),(1382,8),(1398,2)],14)
    for z in (1218,1285,1347):
        m.turn(CORD,(188-(1347-z)*.041,0),[(z-4,10),(z+4,10)],10)

    def pennant(u,v):
        cut = u*(1-.24*(1-abs(2*v-1))*u**3)
        x = (188-5*v)-cut*437
        y = -2-u*(36*sin(u*3.65*pi+v*.87)+19+6*cos(u*6*pi))
        z = 1348-130*v-37*cut*cut+u*22*sin(7*u+.69*v)+9*sin(9*cut)
        return x,y,z

    def stripe(i,j):
        if j in (0,11) or i in (1,11,12):
            return LINEN
        if i in (3,4,5) or (6<=i<=10 and abs(i-8)+abs(j-5.5)<3.1):
            return CANVAS
        return INDIGO

    bolt(m,(32,12),pennant,stripe,free=lambda u,v: .84*u**1.5,rim=LINEN)


def _sheave(m,x,z,r,*,hanger):
    """A grooved elm wheel between iron-bound cheeks. The end of each
    cheek continues to the pin holding the hook or the suspension strop.
    """
    _axle(m,WOOD,x,z,[(-12,r-1),(-10,r),(-6,r),(-3.5,r-5),(3.5,r-5),
                       (6,r),(10,r),(12,r-1)],32)
    for side in SIDES:
        low = z-r*(.76 if hanger else 1.51)
        high = z+r*(1.56 if hanger else .83)
        _timber(m,(x,side*15,low),(x,side*15,high),r*1.12,8,
                mat=FRESH_CUT,tip=1 if hanger else .84,edge=1.9)
        _timber(m,(x,side*19.1,low+3),(x,side*19.1,high-3),r*.31,3.3,mat=IRON)
        m.line(BRASS,[(x,side*21,z),(x,side*26,z)],r*.24,12)
    _axle(m,IRON,x,z,[(-25,5.3),(25,5.3)],16)
    v = z+r*(1.36 if hanger else -1.32)
    _axle(m,IRON,x,v,[(-22,4.5),(22,4.5)],12)
    return v


def _bale(m,x,z):
    """Compressed cotton wrapped in coarse sailcloth and four crossed strops."""
    def soft(a):
        return abs(a)**.32*(1 if a>=0 else -1)

    def ring(h,a,b):
        return [(x+a*soft(cos(tau*j/40)),b*soft(sin(tau*j/40)),
                 z+h+.85*cos(14*pi*j/40)*sin(pi*h/124)) for j in range(40)]

    m.loft(SACK,[ring(h,a,b) for h,a,b in (
        (0,66,48),(4,81,60),(16,89,65),(34,90,68),(58,88,67),
        (74,90,69),(100,90,68),(115,85,65),(122,78,57),(124,64,48))])
    for h,a,b,mat in ((37,90,68,SEAM),(62,89,68,INDIGO),(101,90,68,SEAM)):
        path = ring(h,a,b)
        m.line(mat,path+path[:2],2.8 if mat==INDIGO else 1.55,7)
    for side in SIDES:
        y = side*35
        _binding(m,[(x+dx,y,z+h) for dx,h in (
            (-89,63),(-88,19),(-84,9),(-78,3),(-58,.25),(59,.25),(78,3),(85,11),
            (89,21),(89,103),(84,115),(77,122),(69,124),(-69,124),
            (-78,121),(-85,114),(-89,104),(-89,62))],2.15)
        u = x+side*50
        path = [(x+side*4,-2,z+238),(u,-64,z+115),(u,-68,z+105),
                (u,-68,z+20),(u,-65,z+10),(u,-54,z+1),(u,-48,z-1),
                (u,48,z-1),(u,54,z+1),(u,65,z+10),(u,68,z+20),
                (u,68,z+105),(u,64,z+115),(x+side*4,2,z+238)]
        _binding(m,path,3.91,10)
        _seal(m,x+48,side*68,z+76,side)
    m.block((x,0,z+62),(178,138,128))


def _falls(m):
    # Route from the drum to the foot sheave, over the heel and around
    # the nose, turning outside the jib before descending to the load.
    x,z = DRUM
    foot = (-183,58,z)
    _binding(m,[foot,(-192,61,803),(-190,53,819),(-175,44,832),
                (-131,41,850),(747,43,1218),(775,36,1220),(796,27,1211),
                (812,16,1196),(824,9,1178),(824,0,1124)],3.81)
    for u,v in ((-164,812),(777,1194)):
        m.line(IRON,[(u,-48,v),(u,57,v)],8,12)
        for y in (-36,38):
            m.line(WOOD,[(u,y-7,v),(u,y+7,v)],29,24)
            m.line(BRASS,[(u,y-11,v),(u,y+11,v)],11,16)
    a = _sheave(m,793,1105,32,hanger=True)
    b = _sheave(m,793,710,30,hanger=False)
    _binding(m,[(786,-13,1202),(790,-9,a),(796,9,a),(801,13,1206)],5.52)
    # Under the moving sheave, back up to the standing end of the fall.
    path = [(824,0,1127),(823,0,1106),(821,0,710)]
    path.extend((793+28*cos(pi*j/22),0,710-28*sin(pi*j/22)) for j in range(1,23))
    path.extend(((765,0,1105),(767,0,1118),(778,0,1131),(792,0,a+1)))
    _binding(m,path,3.82,10)
    # The hook is open. Its nose turns back above the eye of the slings.
    m.line(IRON,[(793,0,b+3),(793,0,b-13),(784,0,b-25),(778,0,b-38),
                 (782,0,b-47),(793,0,b-52),(804,0,b-48),(808,0,b-38),
                 (807,0,b-33)],(6,6.5,7,7.5,7.4,7,6.4,5,2),12)
    _bale(m,793,b-52-238)


def crane(m):
    _shoe(m)
    _winding(m)
    _frame(m)
    _falls(m)
