"""Hands at work on the second pier.

The seaward trestle sits between the winding drums. The shade at the
other end catches the sun from the water. Leave the raked leg clear of
the sawyer's grip and the open rib ends visible from the street.
"""
from math import cos, pi, sin, tau

from mathutils import Vector

from build_shuangjin_doors_props import (
    BRASS, CANVAS, CORD, IRON, LINEN, SIDES, WOOD,
)
from .quay_freight import FRESH_CUT, _binding, _timber
from .shipyard_stocks import CEDAR, RED, _run
from .stocks_lifting import INDIGO, _axis, _seize


def _hoop(m,x,y,z,r):
    # Keep the centre open above the tar. A capped tube here hides the swab.
    rows = []
    for j in range(24):
        a = j*tau/24
        rows.append(m.points((x+(r+d)*cos(a),y+(r+d)*sin(a),z+h)
                    for d,h in ((-.94,-1.2),(-.75,1.3),(.94,1.2),(.72,-1.2))))
    for a,b in zip(rows,rows[1:]+rows[:1]):
        for i in range(4):
            m.face(IRON,[a[i-1],a[i],b[i],b[i-1]])


def _pail(m, x, y, level, *, full=True):
    """Hooped elm staves, black pitch and a crooked swab in the warm tar."""
    r = 22
    m.turn(WOOD,(x,y),[(level,18),(level+2,18.7),(level+42,r),
                       (level+43,r-.65),(level+43,r-2),(level+4,16.4)],24)
    for i in range(16):
        t = tau*i/16
        m.line(IRON,[(x+18.45*cos(t),y+18.45*sin(t),level+3),
                     (x+22*cos(t),y+22*sin(t),level+42)],.48,5)
    for z in (6,32,38):
        d = 18.7+(z-2)*.083
        _hoop(m,x,y,level+z,d)
    m.line(IRON,[(x+22.18*cos(pi*i/16),y+10*sin(pi*i/16),
                 level+34+29*sin(pi*i/16)) for i in range(17)],1.53,7)
    for hand in SIDES:
        m.line(BRASS,[(x+hand*20,y,level+34),(x+hand*25,y,level+34)],2.95,9)
    if full:
        m.turn(IRON,(x,y),[(level+26,19.8),(level+28,20.4)],24)
        _timber(m,(x-4,y+3,level+16),(x+18,y-25,level+74),4,5,
                tip=.83,edge=.56,mat=FRESH_CUT)
        m.line(IRON,[(x-4,y+2,level+16),(x+5,y-8,level+38)],4.2,9)
        for offset in (1,3,6):
            m.line(IRON,[(x-10,y+offset,level+28),(x-20,y+offset,level+43.6),
                          (x-22,y+offset,level+42),(x-21.3,y+offset,level+23+offset)],
                   1.43,6)


def _maul(m, x, y, z):
    _timber(m,(x-24,y-4,z+1.68),(x+21,y+3,z+7),4,5,tip=.87,mat=FRESH_CUT,edge=.72)
    m.line(WOOD,[(x+18,y-10,z+7),(x+14,y+14,z+7)],6.71,15)
    for t in (.12,.77):
        def at(u):
            return (x+18-4*u,y-10+24*u,z+7)
        m.line(IRON,[at(t),at(t+.12)],7,15)


def _ladder(m):
    """Level the bottom cut on the pad. Set the top against the fascia."""
    def rise(z):
        return 572-z*.589
    for side in SIDES:
        x = side*32
        _run(m,CEDAR,[[(x+dx,rise(z)+dy,z) for dx,dy in
                      ((-4,-6),(4,-6),(5,-5),(5,5),(4,6),
                       (-4,6),(-5,5),(-5,-5))] for z in (0,269,332)],side)
        for z in (23,234,290):
            p = Vector((x,rise(z),z))
            _timber(m,p+Vector((0,2,-4)),p+Vector((0,-2,4)),
                    11.5,13,mat=IRON,edge=.79)
            m.line(BRASS,[p,p+Vector((side*7,0,0))],2.1,8)
    for j in range(9):
        z = 29.5+j*28.7
        m.line(FRESH_CUT,[(-39,rise(z),z),(39,rise(z),z)],3.78,10)
        for side in SIDES:
            m.line(IRON,[(side*36,rise(z),z),(side*40,rise(z),z)],4.1,8)
    _axis(m,(0,rise(0),6),(0,rise(322),322),10,10,xwidth=72)


def _draped_cloth(m, x, y, z, w):
    """Patched, creased indigo work apron curled around an upper rail."""
    fold = ((-31,-33),(-27,-24),(-16,-11),(-11,-2),(-10,5),(-7,7.4),
            (3,8),(7,6.5),(10,2),(10,-8),(11,-18),(10,-34),(11,-56),(12,-78))
    def surface(u,j,side):
        along, drop = fold[j]
        free = max(0,(j-7)/6)
        tension = sin(6*pi*u+free)+.47*sin(10*pi*u-.72*free)
        return (x+(u-.5)*w, y+along+tension*(1.1+2.8*free)-side*.49*cos(pi*(1-min(1,j/9))),
                z+drop+2*sin(tau*u)*free-.52*side*sin(pi*min(1,j/9)))
    m.shell(INDIGO,16,[i/(len(fold)-1) for i in range(len(fold))],surface)


def stage(m):
    """The tar gang's narrow planked platform. Kept between the two falls."""
    for x in (-135,135):
        for y in (303,400):
            m.box(WOOD,(x,y,120),(16,17,240),1.33)
            m.block((x,y,120),(16,17,240))
            for z in (38,187,219):
                m.box(IRON,(x,y,z),(17,18,6),.69)
                m.line(BRASS,[(x,y,z),(x,y+10,z)],2,7)
        _timber(m,(x,282,242),(x,424,242),17,21,across=(1,0,0))
        _timber(m,(x,290,43),(x,415,43),12,14,across=(1,0,0))
        for side in SIDES:
            a = (x+side*7.9,301,53 if side < 0 else 200)
            b = (x+side*7.9,403,200 if side < 0 else 53)
            _timber(m,a,b,9,8,across=(1,0,0),mat=CEDAR)
        m.block((x,348,129),(22,107,190))
    for y in (303,400):
        _timber(m,(-161,y,202),(161,y,202),14,14)
        for side in SIDES:
            a,b = (side*136,y,107),(side*32,y,202)
            _timber(m,a,b,12,13,mat=CEDAR)
            _seize(m,a,b,21,6,3,1.32)
            _axis(m,a,b,11,3)
    for j in range(6):
        m.box(CEDAR if j%3 else FRESH_CUT,(0,295.5+22*j,255),
              (358-(j*13%19),21.4,10),1.16)
        for x in (-135,135):
            m.turn(IRON,(x,295.5+22*j),[(259,2),(261,2)],8)
    m.block((0,350.5,254.84),(349,132,10))
    for side in SIDES:
        for x in (side*54,side*155):
            m.box(WOOD,(x,416,300),(9,11,112),.75)
            _seize(m,(x,416,244),(x,416,356),89,5,3,1.37)
        _timber(m,(side*47,416,345),(side*168,416,345),10,13,edge=1.1)
        m.block((side*106,416,305),(120,12,90))
    _ladder(m)
    _draped_cloth(m,-103,416,345,67)
    _pail(m,117,354,260)
    _maul(m,-94,331,260)
    m.box(RED,(-87,377,262.25),(39,12,4.5),.79)
    _timber(m,(-107,374,265),(-65,379,265),3,4,mat=IRON,edge=.53)
    m.block((117,354,281),(42,42,42))



# Reed weave and sewn patches on the same moving plate as the edging.
OILSKIN = (2, (.762,.515,.982,.737))
PATCH = (2, (.269,.038,.482,.449))


def _canvas_roof(m):
    """Head and foot bolted to two rails. The centre bows in the wind."""
    from .wharf_cloth import bolt

    def surface(u,v):
        flap = max(0,v*24-21)/3
        run = min(1,v*24/21)
        span = sin(pi*run)
        folds = 2.1*sin(19*pi*u+run)+1.32*sin(31*pi*u+2.1*run)
        return (-1039+276*u, -239-311*run-flap*(12+folds*2),
                359-67*run-32*span+folds*span
                -flap*(25+10*abs(sin(pi*4*u))+1.7*folds))

    def swatch(i,j):
        if j in (0,20,23) or i in (0,31):
            return INDIGO
        if i in (1,2,29,30) or j == 21:
            return LINEN
        if 6 <= i <= 10 and 3 <= j < 8:
            return PATCH
        if i in (8,16,24):
            return CANVAS
        return OILSKIN

    def air(u,v):
        if v > .875:
            return .34*(v-.875)*8
        return .18*sin(pi*v/.875)**2*sin(pi*u)

    bolt(m,(32,24),surface,swatch,free=air,gauge=1.1,rim=INDIGO)
    for i in (3,8,16,24,29):
        for v in (0,1):
            x,y,z = surface(i/32,v*.875)
            m.line(CORD,[(x,y+a,z+b) for a,b in
                         ((-1,1.2),(-9,-1),(-11,-9),(-7,-16),(2,-18),
                          (9,-14),(10,-6),(7,0),(1,1.2))],1.65,7)


def _roll(m,x,y,z,w,r,mat):
    m.line(mat,[(x-w/2,y,z),(x+w/2,y,z)],r,22)
    m.line(WOOD,[(x-w/2-6,y,z),(x+w/2+6,y,z)],r*.33,16)
    for side in SIDES:
        for frac in (.53,.76,.94):
            rr = frac*r
            m.line(CORD,[(x+side*w/2,y+rr*cos(tau*j/20),z+rr*sin(tau*j/20))
                         for j in range(21)],.68,5)
        for k in range(2):
            dx = side*(w*.317+2.5*k)
            m.line(CORD,[(x+dx,y+(r+.4)*cos(tau*j/18),z+(r+.4)*sin(tau*j/18))
                         for j in range(19)],1.39,6)


def _needle_bench(m):
    """A palm, two sailmaker's shears, lengths of thread and a half-cut bolt."""
    from .wharf_cloth import bolt
    for x in (-965,-830):
        for y in (-498,-409):
            m.box(WOOD,(x,y,39),(11,13,78),1.22)
        m.box(FRESH_CUT,(x,-454,73),(16,123,12),1.03)
        _timber(m,(x,-502,27),(x,-406,27),11,9,across=(1,0,0))
    m.box(WOOD,(-898,-449,29),(170,13,12),1.2)
    for j in range(6):
        m.box(WOOD,(-899,-503+20*j,82),(184-(j*9%5),19.45,8),.76)
    m.block((-899,-454,43),(180,115,86))
    _roll(m,-917,-414,99,127,13,LINEN)
    _roll(m,-894,-278,161,154,19,OILSKIN)
    _roll(m,-894,-278,106,160,18,INDIGO)
    _roll(m,-894,-278,51,152,16,CANVAS)
    for x in (-989,-798):
        for z in (51,106,161):
            _timber(m,(x,-242,z),(x,-299,z),10,12,across=(1,0,0))
            m.line(WOOD,[(x,-278,z),(x+(-1 if x>-900 else 1)*32,-278,z)],7.9,10)
        _timber(m,(x,-240,18),(x,-278,169),13,15)
    m.block((-895,-274,95),(192,40,175))

    def length(u,v):
        turn = ((-414,87),(-452,87.6),(-480,87),(-507,87.4),
                (-514,86),(-516,83),(-517,76),(-518,68),(-519,54),(-522,43))
        y,z = turn[round(v*9)]
        return (-970+95*u, y+max(0,v-.58)*5*sin(tau*5*u),
                z+.52*sin(13*u+2*v)-max(0,v-.65)*11*sin(pi*u))

    bolt(m,(16,9),length,lambda i,j: INDIGO if i in (1,2,13) else PATCH,gauge=.83)
    for x,y in ((-859,-429),(-838,-443),(-833,-417)):
        m.turn(CEDAR,(x,y),[(86,8),(88,8),(88.5,3),(104,3),(104.5,7.8),(106,7.8)],14)
        m.turn(CORD,(x,y),[(88,6),(89,6.7),(103,6.7),(104,5.8)],14)
    for side in SIDES:
        x = -841+side*5
        m.line(IRON,[(x+4.4*cos(tau*j/14),-471+5.6*sin(tau*j/14),87.5)
                     for j in range(15)],1.27,6)
        _timber(m,(x,-476,87.5),(-841-side*4,-503,87.4),3,2.7,mat=IRON,tip=.19,edge=.45)
    m.turn(BRASS,(-841,-491),[(87,1.56),(89.8,1.56)],8)


def awning(m):
    """Sewing and splicing trestle in the lee of the stern."""
    for y, z in ((-239,350),(-550,283)):
        for x in (-999,-793):
            m.box(WOOD,(x,y,z/2),(14,14,z),1.38)
            m.block((x,y,z/2),(14,14,z))
            for h in (21,z-27):
                m.box(IRON,(x,y,h),(16,16,11),.61)
                m.line(BRASS,[(x,y,h),(x,y-10,h)],2.72,10)
            _seize(m,(x,y,0),(x,y,z),z-12,7,4,1.6)
            dx = -1 if x > -900 else 1
            _timber(m,(x,y,z-91),(x+dx*53,y,z-2),10,12,mat=FRESH_CUT)
        m.box(WOOD,(-900,y,z),(284,17,17),1.48)
        m.block((-900,y,z),(281,17,17))
    for x in (-999,-793):
        _timber(m,(x,-239,305),(x,-550,238),11,15,across=(1,0,0))
        _timber(m,(x,-239,209),(x,-338,283),11,14,across=(1,0,0))
        _timber(m,(x,-550,151),(x,-486,253),11,14,across=(1,0,0))
        _timber(m,(x,-240,18),(x,-550,18),13,16,across=(1,0,0))
        m.block((x,-396,18),(12,310,16))
        m.block((x,-396,273),(13,310,72))
        # Tie both feet into the end posts with a pair of deck cleats.
        for y in (-286,-504):
            m.box(FRESH_CUT,(x,y,7),(40,18,14),1)
            m.block((x,y,7),(40,18,14))
    _canvas_roof(m)
    _needle_bench(m)
    for j in range(4):
        m.block((-901,-278-j*77,(331,301,282,271)[j]),(250,78,9))



def _curl(m, x, y, z, r, yaw):
    """A thin shaving rolled up into a spiral. Seat the curl on the board."""
    rows = []
    for i in range(21):
        t = -pi/2-i*tau/13
        radius = r*(1-i*.035)
        ring = []
        for w, d in ((-1.3,0),(1.3,0),(1.3,.32),(-1.3,.32)):
            u = (radius+d)*cos(t)
            ring.append((x+u*cos(yaw)-w*sin(yaw),y+w*cos(yaw)+u*sin(yaw),
                         z+r+(radius+d)*sin(t)))
        rows.append(ring)
    m.loft(FRESH_CUT,rows)


def _plane(m,x,y,z):
    """The throat is open either side of the cutting iron."""
    for offset in SIDES:
        m.box(CEDAR,(x+offset*10,y,z+3),(18,10,6),.93)
        m.box(WOOD,(x,y+offset*5,z+4),(28,2.4,7),.87)
    _timber(m,(x-.72,y,z+.2),(x+7,y,z+19),2.1,9,mat=IRON,edge=.41)
    _timber(m,(x-2,y,z+2),(x+2,y,z+13),2.8,8,mat=FRESH_CUT,edge=.4)
    m.line(WOOD,[(x+14,y-21,z+8),(x+14,y+21,z+8)],3.32,11)
    for side in SIDES:
        m.line(IRON,[(x+14,y+side*11,z+8),(x+14,y+side*13,z+8)],3.71,12)


def _bow_saw(m,x,y):
    """A tensioned frame, set down with a foot each side of the blade."""
    def at(along,up):
        return x+along,y+.74*up,up
    for side in SIDES:
        a = 49*side
        b = 44*side
        _timber(m,at(a,2.3),at(b,47),4,6,mat=FRESH_CUT)
        m.box(IRON,at(a,2.8),(6,8,5.6),.56)
    _timber(m,at(-51,26),at(51,26),5,4,mat=WOOD)
    _timber(m,at(-50,8),at(50,8),6,1.3,mat=IRON,edge=.24,across=(0,1,-.74))
    for j in range(23):
        l = -46+j*4
        a,b,c = at(l,6.1),at(l+3,6.1),at(l+1,3.8)
        m.loft(IRON,[[(u,v+dy,w) for u,v,w in (a,c,b)] for dy in (.39,-.39)])
    m.line(CORD,[at(-45,44),at(0,42),at(45,45)],1.5,8)
    _timber(m,at(-6,26),at(5,49),2,3,mat=CEDAR)
    m.block(at(0,23),(99,19,46))


def plane_bench(m):
    """Mark the next wale on a trestle below the open side of the hull."""
    for x in (-178,172):
        for side in SIDES:
            a = (x,-397+side*51,4)
            b = (x,-397+side*24,87)
            _timber(m,a,b,12,15,mat=WOOD)
            m.box(IRON,(x,a[1],4.5),(15,18,9),1.16)
            _timber(m,b,(x*.65,-397+side*39,35),10,9,mat=CEDAR)
            _axis(m,a,b,13,3)
        _timber(m,(x,-448,80),(x,-346,80),16,19,across=(1,0,0))
        _timber(m,(x,-447,34),(x,-347,34),8,15,across=(1,0,0))
        m.block((x,-397,56),(17,94,56))
    for y in (-432,-362):
        _timber(m,(-197,y,34),(193,y,34),11,11)
    for j in range(5):
        m.box(CEDAR if j==4 else WOOD,(0,-439+j*21,91),(456-j*4,20.3,10),1.23)
    m.block((0,-397,91),(450,104,10))
    for i in (-3,-1,1,3):
        m.box(FRESH_CUT,(-7,-399+i*8,44.45),(429+(i%3)*17,14.7,13),1.28)
    m.block((-7,-398,44.45),(445,62,12))
    # A red snap-line on the notched blank. Leave a slim unpainted edge
    # and a pair of square dogs to take the force of the first cut.
    m.box(FRESH_CUT,(2,-382,102),(568,44,12),1.25)
    m.block((2,-382,102),(567,43,12))
    m.line(RED,[(-270,-370,108),(0,-371,108),(276,-374,108)],.61,5)
    for x in (-184,184):
        for side in SIDES:
            y = -382+side*24
            m.box(WOOD,(x,y,96),(14,7,19),.88)
            m.turn(IRON,(x,y),[(104,2.1),(107,2.1)],8)
        _timber(m,(x-21,-410,99),(x+32,-410,99),5,7,tip=.28,mat=CEDAR,edge=.71)
    _plane(m,8,-389,108)
    _maul(m,88,-426,96)
    _bow_saw(m,-94,-465)
    for i in range(17):
        _curl(m,-42-.41*i*i,-399+(i*13%32),108,1.7+.79*(i%4),1.03*i)
    # A wooden try square and a small brass scribe, within the joiner's reach.
    m.box(RED,(-158,-429,98),(10,37,4),.8)
    m.box(FRESH_CUT,(-124,-442,98),(72,10,3.75),.68)
    m.line(BRASS,[(-131,-422,97.4),(-99,-430,97.4)],1.49,8)
    for i in range(12):
        x = -145+i*4.75
        m.line(IRON,[(x,-446,99.8),(x,-443+2*(i%3==0),99.8)],.56,5)


def _hank(m,cx,cy,z,r,turns):
    path = []
    for j in range(turns*22+1):
        t = tau*j/22
        a = r-j*.192
        path.append((cx+a*cos(t),cy+a*sin(t),z+2.43+.17*sin(t*4)+(.17 if z==0 else 0)))
    m.line(CORD,path,2.43,6)
    a = path[-1]
    m.line(CORD,[a,(cx+6,cy+2,z+4),(cx+3,cy-5,z+5),
                 (cx-5,cy-11,z+6.4),(cx-16,cy-16,z+7)],2.38,7)


def baulks(m):
    """Air space between the seasoned planks, pegged battens and cut logs."""
    for y in (245,489):
        m.box(WOOD,(911,y,10),(202,31,20),1.5)
        m.block((911,y,10),(202,31,20))
        for j in range(1,6):
            m.box(WOOD,(888,y,24+j*19),(136,12,8),1)
    for j in range(6):
        for i in range(4):
            x = 839+32*i
            y = 372+7*sin(j*3+i)
            z = 25.5+j*19
            length = 414-9*(j%4)-7*((j*5+i)%4)
            m.box(FRESH_CUT if (i+j)%4 else CEDAR,(x,y,z),(30,length,11),1.08)
            for sign in SIDES:
                m.line(RED,[(x-8,y+sign*length*.5,z-3),
                           (x+7,y+sign*length*.5,z+2)],.87,6)
    m.block((888,371,73),(126,386,105))
    for y in (241,493):
        for j in range(4):
            m.line(CORD,[(x,y+4*j,z) for x,z in
                         ((819,65),(819,124),(824,128),(949,128),(953,124),
                          (953,22),(948,18),(822,18),(819,22),(819,69))],2.57,6)
        _timber(m,(820,y+5,131),(889,y+7,131),6,8,mat=WOOD,edge=.67)
    # Two rough rounds sit outside the boards, chocked against the lower rail.
    for j in range(2):
        x = 979+6*j
        z = 43+44*j
        for mat,r,a,b in ((WOOD,22.7,183,568),(CEDAR,21,179,572)):
            m.line(mat,[(x,a+j*17,z),(x,b-j*35,z)],r,13)
        for y in (263,465):
            m.line(IRON,[(x,y,z),(x,y+11,z)],23.38,13)
        m.block((x,371,z),(46,364,45))
    for y in (245,489):
        m.box(WOOD,(1006,y,40),(13,21,44),1)
    _hank(m,884,351,126,51,10)
    m.block((885,354,128),(90,90,5))



def _net(m):
    """A web of linen and tarred twine gathered into three long scallops."""
    cols,rows = 24,23

    def knot(i,j):
        u,v = i/cols,j/rows
        gather = sin(pi*u)
        bias = .68+.32*cos(6*pi*u)
        drape = sin(pi*v)
        return (873+39*gather*drape+13*sin(5*pi*u)*(1-v)+8*drape*sin(6*pi*u-1.3*v),
                -540+325*u+gather*(16*drape+8*sin(4*pi*u))*(1-v),
                266-9*u-12*gather-17*abs(sin(pi*u*3.0))-
                (1-v)*(163+44*bias-64*u+23*gather))

    for hand in SIDES:
        for k in range(-rows-1,cols+rows+1,2):
            nodes = [knot(k+hand*j,j) for j in range(rows+1) if 0<=k+hand*j<=cols]
            if len(nodes)>1:
                m.line(LINEN if hand==1 else CORD,nodes,1.03,5)
    for j in (0,rows):
        m.line(CORD,[knot(i,j) for i in range(cols+1)],2.33,7)
    for i in (0,cols):
        m.line(CORD,[knot(i,j) for j in range(rows+1)],2.13,7)
        for j in (3,11,20):
            x,y,z = knot(i,j)
            m.line(CORD,[(848,y,z+7),(x,y,z),(848,y,z-7)],1.91,6)
    # Each sinker and float is pierced by the footrope or headrope.
    for i in range(1,cols,2):
        x,y,z = knot(i,0)
        m.turn(IRON,(x,y),[(z-7,2.2),(z-4,3.8),(z+1,3.4),(z+3,2.2)],8)
        x,y,z = knot(i,rows)
        m.line(FRESH_CUT,[(x,y+s,z) for s in (-9,-7,-3,3,7,9)],
               (2.2,4.5,6,6,4.5,2.2),9)
    for i in range(0,cols+1,4):
        a = knot(i,rows)
        x,y,z = a
        h = 284-9*i/cols
        _binding(m,[a,(860,y,h-7),(856,y,h+5),
                    (847,y,h+10),(835,y,h+3),(838,y,h-8),
                    (859,y,h-10),a],1.9,6)


def net_rack(m):
    """The riggers' last net. Float up, lead down, two patches to go."""
    for y,h in ((-540,284),(-215,275)):
        m.box(WOOD,(886,y,10),(164,29,20),1.1)
        m.block((886,y,10),(163,29,20))
        _timber(m,(848,y,14),(848,y,h+24),16,17,edge=1.18,tip=.86)
        _timber(m,(951,y,11),(848,y,138),11,11,mat=WOOD)
        _axis(m,(951,y,11),(848,y,138),11,4)
        m.block((848,y,155),(15,16,286))
        for z in (34,105,257,h+15):
            m.box(RED if z==257 else IRON,(848,y,z),(18,18,9),.9)
            m.line(BRASS,[(848,y,z),(861,y,z)],2.9,8)
        _seize(m,(848,y,0),(848,y,h),246,7.8,4,1.74)
        m.turn(WOOD,(848,y),[(h+22,8),(h+26,12),(h+37,9),(h+45,3)],10)
    m.line(WOOD,[(848,-568,285),(848,-185,274)],8.79,12)
    _timber(m,(848,-541,47),(848,-214,47),9,10,across=(1,0,0))
    m.block((864,-378,158),(52,330,229))
    _net(m)
    _pail(m,942,-285,0,full=False)
    m.block((942,-285,21),(42,42,42))
    _hank(m,948,-423,0,51,9)
    m.block((948,-423,2),(94,95,4))
    for j,mat in enumerate((WOOD,RED,FRESH_CUT)):
        _timber(m,(932+j*10,-285,3.85),(919+j*22,-297+j*10,74-j*8),5.9,7,mat=mat,tip=.5)
    # A pair of long net needles hang through the cinch on the outer post.
    for n,y in enumerate((-529,-550)):
        _binding(m,[(846,-540,250),(861,y,243),(870,y,224),
                    (861,y,215),(850,-540,246)],1.38,6)
        _timber(m,(866,y,171-13*n),(865,y,225),8,5,mat=FRESH_CUT,tip=.5)
        for j in range(8):
            z = 189+3*j
            m.line(CORD,[(866+4.8*cos(tau*i/8),y+3.3*sin(tau*i/8),z)
                         for i in range(9)],1.67,5)


def _cask(m,x,y,h,r):
    def width(t):
        return r*(.86+.14*sin(t*pi))
    for i in range(14):
        a,b = (tau*(i+t)/14 for t in (.015,.985))
        _run(m,WOOD if i%4 else CEDAR,[[(x+cos(t)*(width(j/8)-dr),
                        y+sin(t)*(width(j/8)-dr),j*h/8) for t,dr in
                      ((a,3.2),(a,0),(b,0),(b,3.2))] for j in range(9)],i)
    m.turn(WOOD,(x,y),[(0,width(0)-1),(h*.5,r-2.8),(h-2,width(1)-1)],20)
    for t in (.07,.21,.78,.93):
        d = width(t)
        m.turn(IRON,(x,y),[(h*t-3,d-1),(h*t-2.3,d+1),
                            (h*t+2.3,d+1),(h*t+3,d-1)],20)
        m.line(BRASS,[(x-d+3,y,h*t),(x-d-2,y,h*t)],1.9,8)
    _timber(m,(x-2,y-r*.83,h-1),(x+3,y+r*.83,h-1),4,11,
            across=(1,0,0),mat=FRESH_CUT)
    m.turn(RED,(x-12,y+10),[(h-3,4),(h+1,6)],10)
    m.block((x,y,h/2),(r*1.74,r*1.74,h))


def anchor(m):
    """A spare two-fluked iron anchor lashed to a standing cradle."""
    for y in (349,517):
        m.box(WOOD,(-922,y,7.5),(179,25,15),1.4)
        m.block((-922,y,7.5),(178,25,15))
        _timber(m,(-882,y,13),(-897,y,233),15,17,tip=.84)
        _timber(m,(-852,y,8),(-896,y,176),12,14,mat=WOOD)
        _timber(m,(-983,y,13),(-896,y,174),12,13,mat=FRESH_CUT)
        m.block((-890,y,116),(24,17,219))
        _axis(m,(-983,y,13),(-896,y,174),12,4)
    for z in (52,154,206):
        x = -882-15*z/220
        _timber(m,(x,329,z),(x,537,z),14,14,across=(1,0,0))
    # Crown sitting in the chock. The two splayed bills and their broad
    # palms reach up either side of the tapering shank.
    m.box(WOOD,(-975,433,10),(68,115,20),1.8)
    m.block((-975,433,10),(68,115,20))
    _timber(m,(-975,433,18),(-928,433,250),24,26,tip=.66,mat=IRON,edge=4)
    for side in SIDES:
        path = [(-975,433+side*v,z) for v,z in ((0,27),(45,32),(88,51),
                                                   (120,77),(139,106))]
        m.line(IRON,path,(13,12,10,9,7),10)
        a,b = (433+side*y for y in (122,141))
        _timber(m,(-975,a,77),(-975,b,138),21,49,mat=IRON,
                across=(1,0,0),tip=.097)
        m.line(BRASS,[(-966,a,86),(-983,a,86)],3.32,9)
        m.block((-975,433+side*89,60),(28,101,58))
    _timber(m,(-935,299,209),(-935,567,209),26,39,across=(1,0,0),mat=WOOD)
    for y in (310,337,411,455,529,556):
        m.box(IRON,(-935,y,209),(41,8,28),.86)
        m.line(BRASS,[(-953,y,209),(-957,y,209)],3.09,10)
    for y in (349,517):
        for j in range(4):
            t = y-7+4.4*j
            m.line(CORD,[(x,t,z) for x,z in ((-948,196),(-955,201),(-955,219),
                    (-947,224),(-911,224),(-890,220),(-884,198),(-898,192),
                    (-949,192),(-953,204))],2.51,7)
    m.line(IRON,[(-924,433+24*cos(tau*i/30),266+24*sin(tau*i/30))
                 for i in range(31)],5.41,9)
    _binding(m,[(-936,433,283),(-916,433,286),(-922,444,297),
                (-938,446,281),(-943,433,218),(-967,411,159),
                (-998,410,76),(-1017,423,21),(-1019,450,4)],3.87,8)
    m.block((-950,433,151),(60,32,255))
    m.block((-935,433,209),(39,266,26))
    _cask(m,-969,221,108,43)
    _cask(m,-859,234,87,37)
    _hank(m,-969,221,109,31,5)
