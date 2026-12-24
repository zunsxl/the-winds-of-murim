"""D1 arrival quay, ART-027. The transfer from wet sling to dry tea case.

The derrick faces seaward along +X. Its two shoes straddle the clear 320 cm
embankment. The cart faces inland, with both grips down and a chock under
each tyre. Measurements below are in centimetres before bottom-centering.
"""
from math import ceil, cos, pi, sin, tau

from mathutils import Vector

from build_shuangjin_doors_props import (
    BLUE, BRASS, CORD, IRON, PAPER, PLANK, SACK, SEAM, SIDES, WICKER, WOOD, mapping,
)

# A single board between the dark joints of TradeClamp's planking.
FRESH_CUT = (1, (.012, .835, .238, .914))


def _section(x, y, z, edge):
    """Eight-sided sawn stock, with the arrises worn back."""
    a, b, c = x/2, y/2, edge
    return [(-a+c,-b,z), (a-c,-b,z), (a,-b+c,z), (a,b-c,z),
            (a-c,b,z), (-a+c,b,z), (-a,b-c,z), (-a,-b+c,z)]


def _orient(m, first, start, end, across):
    # Cut UVs while the timber is upright. The grain must turn with every
    # spoke, knee, grip and spar, including those at nearly forty-five degrees.
    for i in range(first, len(m.faces)):
        points = [m.vertices[k] for k in m.faces[i]]
        if m.mats[i] == FRESH_CUT:
            points = [Vector((p.z,p.x,p.y)) for p in points]
        m.uvs[i] = mapping(points, m.mats[i][1])
    w = (Vector(end) - Vector(start)).normalized()
    u = Vector(across).cross(w).normalized()
    v = w.cross(u)
    if u.length_squared < .99:
        raise ValueError('Invalid cross-section direction')
    for j in range(min(m.faces[first]), len(m.vertices)):
        x, y, z = m.vertices[j]
        m.vertices[j] = Vector(start) + x*u + y*v + z*w


def _timber(m, start, end, width, depth, *, mat=WOOD, edge=1.2, tip=1, across=(0,1,0)):
    length = (Vector(end)-Vector(start)).length
    edge = min(edge, min(width,depth)*min(tip,1)*.19, length*.15)
    first = len(m.faces)
    m.loft(mat, [_section(width*scale-cut, depth*scale-cut, z, edge)
                 for z, scale, cut in ((0,1,edge), (edge,1,0), (length-edge,tip,0), (length,tip,edge))])
    _orient(m, first, start, end, across)


def _axle(m, mat, x, z, stock, segments=16):
    first = len(m.faces)
    m.turn(mat, (0,0), stock, segments)
    _orient(m, first, (x,0,z), (x,1,z), (0,0,1))


def _rim(m, mat, center, section, segments, begin=0, end=tau):
    """Revolve a closed (radius, axial offset) section around Y, no internal cap."""
    x, y, z = center
    rows = []
    whole = end-begin == tau
    for i in range(segments if whole else segments+1):
        t = begin+(end-begin)*i/segments
        rows.append(m.points((x+cos(t)*r, y+dy, z+sin(t)*r) for r,dy in section))
    if whole:
        rows.append(rows[0])
    else:
        m.face(mat, rows[0][::-1])
        m.face(mat, rows[-1])
    for low, high in zip(rows,rows[1:]):
        for j in range(len(section)):
            m.face(mat,[low[j-1], low[j], high[j], high[j-1]])


def _seal(m, x, y, z, side):
    """Indigo parcel tie with an off-centre split bamboo tally and brass eye."""
    m.line(BLUE, [(x-2,y,z+9), (x+1,y+side*2,z+5), (x-2,y+side*3,z+3),
                  (x-5,y+side*3,z+6), (x-3,y+side*2,z+9), (x+5,y,z+10)], 1.15)
    _timber(m, (x+2,y+side*2,z-12), (x-2,y+side*3,z+5), 6.6, 1.3,
            mat=PAPER, edge=.4)
    m.line(BRASS, [(x-1.5,y+side*2,z+3), (x-1.5,y+side*4,z+3)], 1.3, 10)
    for i in range(2):
        a = x+.5+i*.5
        m.line(BLUE, [(a-3,y+side*3.3,z-4-i*2.6), (a+3,y+side*3.3,z-3-i*2.6)], .62, 6)


def _stations(path, spacing):
    path = list(map(Vector, path))
    stations = [path[0]]
    for a,b in zip(path,path[1:]):
        count = ceil((b-a).length/spacing)
        stations.extend(a.lerp(b,j/count) for j in range(1,count+1))
    return stations


def _cord_uv(m, first, stations, sides, radius):
    # Arc length follows the fibres horizontally within the clamped chart.
    u = .52
    dv = tau*radius*.0038/sides
    for i,(a,b) in enumerate(zip(stations,stations[1:])):
        du = (b-a).length*.0038
        if u+du > .73:
            u = .52
        for j in range(sides):
            v = .375 + (j-sides/2)*dv
            m.uvs[first+2+sides*i+j] = [(u,v), (u,v+dv), (u+du,v+dv), (u+du,v)]
        u += du


def _binding(m, path, radius, sides=8):
    stations = _stations(path,22)
    first = len(m.faces)
    m.line(CORD,stations,radius,sides)
    _cord_uv(m,first,stations,sides,radius)


def _wheel(m, side):
    x, y, z = -57, side*58, 44
    # Six scarfed felloes, two spokes per felloe. A single iron tyre cinches
    # them, with the inner lip of the rim still visible on both sides.
    for k in range(6):
        t = k*pi/3 + pi/12
        _rim(m, WOOD if k != 4 or side == 1 else PLANK, (x,y,z),
             [(36,-3), (37,-4.4), (42,-4.4), (43,-3.4), (43,3.4),
              (42,4.4), (37,4.4), (36,3)], 8, t+.002, t+pi/3-.002)
    _rim(m, IRON, (x,y,z), [(42.8,-3.9), (43.6,-3.9), (44,-3.4),
                             (44,3.4), (43.6,3.9), (42.8,3.9)], 48)
    for i in range(12):
        t = tau*i/12
        def radial(r, dish):
            return x+r*cos(t), y+side*dish, z+r*sin(t)
        _timber(m, radial(8,1.6), radial(36.9,0), 5.3, 4.5, edge=.7, tip=.61)
        if i%2 == 0:
            m.line(IRON, [radial(39,3.9), radial(39,5.1)], 1.1)
    _axle(m, WOOD, x,z, [(y+j,r) for j,r in ((-9,8),(-8.5,9.2),(-5,9.2),(-3,10.5),
                                                (3,10.5),(5,9.2),(8.5,9.2),(9,8))])
    for a in (-6.6,6.6):
        _axle(m, IRON, x,z, [(y+a-1.3,9.3), (y+a-1,9.8), (y+a+1,9.8), (y+a+1.3,9.3)])
    m.line(IRON, [(x,y+side*8,z), (x,side*70,z)], (6.7,5.7), 12)
    m.line(BRASS, [(x-1,side*68,z-6.8), (x+1,side*68,z+7.5)], 1.2)


def handcart(m):
    """Parked with a flat bed. Chest bearers land directly on the deck at Z55."""
    _axle(m, WOOD, -57,44, [(-55,5.8),(-44,5.8),(-42,6.4),(42,6.4),(44,5.8),(55,5.8)])
    for side in SIDES:
        _wheel(m, side)
        # A broad taper to hand size, then a replaceable block at the wear face.
        y = side*36
        _timber(m, (-132,y,43), (14,y,43), 12, 9)
        _timber(m, (11,y,43), (112,y,10), 11.5, 8.8, tip=.62)
        _timber(m, (106,y,12), (132,y,5), 7.1, 6.1, tip=.8)
        m.box(PLANK, (125,y,2.4), (13,6.4,4.8), .8)
        for j in range(4):
            x = 110 + j*2.5
            _timber(m, (x,y,11-(x-110)*.27), (x+2,y,10.46-(x-110)*.27),
                    7.7, 6.8, mat=CORD, edge=.55)
        # Keeled chocks, with their extraction cords hitched to the bed.
        m.box(WOOD, (-87,side*58,2.3), (15,10,4.6), .7)
        _timber(m, (-93,side*58,13.6), (-77,side*58,2.4), 5, 10, tip=.53)
        _binding(m,[(-92,side*58,11),(-106,side*55,8),(-112,side*50,13),
                    (-115,side*47,27),(-118,side*44,51)],.82)
        m.box(WOOD,(-62,side*45.4,58.3),(140,4.4,10.6),.9)
        for x in (-124,-10,2):
            m.line(IRON,[(x,side*44,59),(x,side*48.2,59)],1.5)
        m.block((-57,side*58,44),(79,15,88))
        m.block((58,y,25),(110,9,19))
        m.block((119,y,8),(26,9,16))
    for x in (-124,-16):
        m.box(WOOD,(x,0,43),(10,87,11))
        for s in SIDES:
            m.box(IRON,(x,s*36,42),(4,11,14),.6)
    for j in range(7):
        m.box(WOOD,(-62,12.3*(j-3),52),(140,12,6),.65)
    m.box(WOOD,(-128,0,59),(7,89,10))
    m.block((-62,0,44.5),(139,92,21))


def tea_case(m):
    """Battened case, re-roped after replacing the near corner and one slat."""
    # Two runners sit on separate lines of deck planking.
    for s in SIDES:
        m.box(WOOD,(0,s*27,2.5),(111,7,5),.7)
        m.box(WOOD,(0,0,7 if s<0 else 62),(113,74,5))
    m.box(SACK,(0,0,34),(104,66,53),3)
    for s in SIDES:
        for t in SIDES:
            x, y = s*53, t*35
            _timber(m,(x,y,4.5),(x,y,63.5),8,8,mat=FRESH_CUT if s==1 and t==-1 else WOOD)
            for h in (10,58):
                m.box(IRON,(x,y,h),(8.7,8.7,4.7),.6)
                m.line(BRASS,[(x,y+t*3,h),(x,y+t*5,h)],1.15)
        for i in range(9):
            z = 11.9 + 5.54*i
            m.box(WOOD if i != 3 or s>0 else FRESH_CUT, (0,36*s,z),(100,3,5.1),.56)
            m.box(WOOD,(54*s,0,z),(3.2,65,5.1),.56)
        # Recessed handles between the outboard straps.
        for t in SIDES:
            m.line(IRON, [(s*54,t*15,42),(s*58,t*15,42)],2.8)
        m.line(CORD,[(s*57,-15,42),(s*58,-14,36),(s*59,-10,32),
                     (s*59,8,32),(s*58,14,35),(s*57,15,42)],1.45)
        m.box(WOOD,(s*39,0,66),(7.5,76,4),.75)
        # The turn of the doubled rope follows the arris. Its shadow breaks
        # the line of the much thinner slats on both long sides.
        for j in range(2):
            x = 28*s+2.2*j
            _binding(m,[(x,38,27),(x,38,8),(x,35,4.2),(x,-35,4.2),
                        (x,-38,8),(x,-38,62),(x,-35,65),(x,35,65),
                        (x,38,62),(x,38,27)],1.07)
        m.line(CORD,[(28*s-1,-39,50),(28*s+1,-40,48),(28*s+4,-39,51),
                     (28*s+1,-39,53),(28*s-1,-39,50)],1.65)
    _seal(m,29,-38,40,-1)
    m.block((0,0,32.25),(114,78,64.5))


def _bale(m):
    """A yielding sewn bundle with two reeved slings and a lighter cross-tie."""
    def corner(a):
        return (abs(a)**.38) * (1 if a>=0 else -1)
    def loop(z, w, d):
        ripple = 0 if z in (136,214) else 1.1
        return [(504+w*corner(cos(i*pi/16)),d*corner(sin(i*pi/16)),
                 z+ripple*cos(i*3*pi/8)) for i in range(32)]
    m.loft(SACK,[loop(z,w,d) for z,w,d in ((136,36,47), (138,43,54), (146,48,59),
                    (162,50,61), (176,49,60), (188,50,61), (203,48,60),
                    (210,45,55), (214,37,48))])
    for z,w,d,mat in ((160,50,61,CORD), (181,49.5,60.5,CORD), (201,49,60,SEAM)):
        path=loop(z,w,d)
        m.line(mat,path+path[:1],1.05)
    # The wrap over the top runs under the main wet slings.
    for s in SIDES:
        y = 25*s
        _binding(m,[(455,y,175),(455,y,200),(459,y,209),(469,y,214),
                    (539,y,214),(549,y,209),(553,y,200),(553,y,149),
                    (550,y,141),(541,y,136),(467,y,136),(458,y,141),
                    (455,y,149),(455,y,175)],1.35)
        x = 504+s*26
        _binding(m,[(504+s*3,-2,290),(x,-55,210),(x,-60,202),
                    (x,-61,189),(x,-61,155),(x,-58,144),(x,-52,138),
                    (x,-45,135),(x,45,135),(x,52,138),(x,58,144),
                    (x,61,155),(x,61,189),(x,60,202),(x,55,210),
                    (504+s*3,2,290)],2.15,10)
        for t in SIDES:
            m.line(CORD,[(x-2,t*59,204),(x+3,t*59,204),
                         (x+3,t*57,207),(x-2,t*57,207)],1.25)
    _seal(m,530,-61,193,-1)
    m.block((504,0,175),(98,122,81))


def _block(m, x, z, r):
    """Cheek plates sandwich a grooved sheave. The rope runs in its waist."""
    _axle(m,WOOD,x,z,[(-5.5,r-.8),(-4.5,r),(-2,r),(-1,r-2),(1,r-2),
                       (2,r),(4.5,r),(5.5,r-.8)],24)
    for s in SIDES:
        _timber(m, (x,s*7,z-r*.85), (x,s*7,z+r*1.27), r*1.2, 3.8,
                mat=PLANK, tip=.68)
        m.line(IRON, [(x,s*7,z),(x,s*10,z)], r*.27,12)
    _axle(m,IRON,x,z,[(-11,2.7),(11,2.7)],12)


def _windlass(m):
    # The drum projects over the apron, beyond the two inland uprights.
    x, z = -197, 119
    _axle(m, WOOD,x,z,[(-50,6),(-47,7),(-27,7),(-26,16),(-23,17),(-21,17),
                       (-20,12),(20,12),(21,17),(23,17),(26,16),(27,7),(57,7),(59,6)],24)
    for s in SIDES:
        m.box(WOOD,(-186,36*s,z),(40,13,26),2.7)
        m.box(IRON,(-201,36*s,z),(7,15,28),1)
        _axle(m,IRON,x,z,[(36*s-8,9),(36*s+8,9)])
        _axle(m,IRON,x,z,[(23*s-1,17.5),(23*s+1,17.5)],24)
    # One helical wrap ends at the rising fall, on the off side of the drum.
    m.line(CORD,[(x-13.4*cos(i*tau/18), -18+i/6, z+13.4*sin(i*tau/18))
                 for i in range(109)],1.55,7)
    _rim(m,IRON,(x,49,z),[(15,-2),(18,-2),(18,2),(15,2)],24)
    for i in range(8):
        t = i*pi/4
        a,b = cos(t),sin(t)
        _timber(m, (x+a*5,49,z+b*5), (x+a*16,49,z+b*16),4,4,edge=.5)
        _timber(m, (x+a*17,49,z+b*17), (x+a*20,49,z+b*20),5,4,mat=IRON,edge=.5,tip=.68)
    _timber(m, (-181,49,z+9), (-170,49,z+29), 6,5, mat=IRON)
    m.line(BRASS,[(-171,41,z+26),(-171,53,z+26)],2.3)
    _timber(m,(x+5,59,z+10),(x-11,59,z-29),7,5,edge=.8)
    _axle(m,IRON,x-10,z-27,[(55,2.5),(80,2.5)])
    _axle(m,FRESH_CUT,x-10,z-27,[(64,3.8),(67,4.2),(78,4.2),(81,3.8)])
    _axle(m,BRASS,x,z,[(60,4.8),(62,4)],12)
    m.block((-197,0,119),(43,103,41))


def _feet(m):
    # Three iron bearing plates over the actual level face of each capstone.
    for x in (-174,174):
        for y in (-87,0,87):
            m.box(IRON,(x,y,3),(22,20,6),.8)
        m.box(WOOD,(x,0,15),(23,210,18),1.8)
        for s in SIDES:
            m.box(IRON,(x,s*88,15),(25,9,20))
            m.turn(IRON,(x,96*s),[(23,4),(25,4),(25,2.5),(28,2.3)],8)
        m.block((x,0,12),(24,207,24))
    # Two posts behind the shaft, with diverging feet. Paired cheeks receive
    # the back end of the spar and keep the drum fall centred in their gap.
    for s in SIDES:
        _timber(m,(-174,s*36,22),(-174,s*22,451),19,23,tip=.87)
        _timber(m,(-174,s*83,21),(-174,s*36,94),10,12,across=(1,0,0))
        _timber(m,(174,s*84,21),(186,s*8,235),14,15,across=(1,0,0))
        for z in (37,162,397):
            y = s*(36-(z-22)*14/429)
            m.box(IRON,(-174,y,z),(22,25,7),.92)
            m.line(BRASS,[(-174,y+10*s,z),(-174,y+14*s,z)],1.9)
        m.block((-174,s*31,222),(23,35,410))
        m.block((181,s*54,69),(17,47,100))
    _timber(m,(174,0,17),(202,0,527),22,30,tip=.91,edge=2)
    for z in (47,84,273,312,472,508):
        x = 174+(z-17)*28/510
        m.box(IRON,(x,0,z),(24,31,8))
        for s in SIDES:
            m.line(BRASS,[(x,14*s,z),(x,17*s,z)],2)
    for s in SIDES:
        _timber(m,(186,14*s,231),(224,14*s,316),9,8,mat=FRESH_CUT)
    # Stair-step the sloping king post collision, keeping all low boxes
    # outside the published 3.20 m lane.
    for i in range(3):
        m.block((178+i*8.4,0,93+i*148),(29,33,150))


def _lamp_arm(m):
    # The suspension plate faces the apron, away from the moving crank.
    m.box(WOOD,(-191,-60,309),(22,88,12),1.2)
    _timber(m,(-176,-29,244),(-191,-55,308),9,8,across=(1,0,0))
    m.line(IRON,[(-201,-28,309),(-164,-28,309)],2.2)
    for y in (-97,-65):
        m.box(IRON,(-191,y,310),(23,4,14),.6)
    m.block((-191,-60,309),(22,88,12))


def _running_rope(m, path):
    """A laid three-strand profile around the sheaves in the XZ plane."""
    # Long planar projections put the shadows between the atlas ropes across
    # the cable. Run the braid along its length in short, equal-scale cuts.
    stations = _stations(path,3.5)
    rings = []
    distance = 0
    for i,p in enumerate(stations):
        prev = stations[max(0,i-1)]
        distance += (p-prev).length
        axis = (stations[min(len(stations)-1,i+1)]-prev).normalized()
        ring = []
        for j in range(9):
            t = tau*(j/9+distance/72)
            r = 1.46 if j%3 == 0 else 1.76
            ring.append(p+r*Vector((axis.z*cos(t),sin(t),-axis.x*cos(t))))
        rings.append(ring)
    first = len(m.faces)
    m.loft(CORD,rings)
    _cord_uv(m,first,stations,9,1.7)


def _head(m):
    _timber(m,(-211,0,409),(485,0,539),29,27,tip=.8,edge=2.1)
    _timber(m,(-174,0,369),(35,0,452),16,17,tip=.85)
    _timber(m,(189,0,283),(440,0,526),18,21,tip=.87)
    # The fork extends past the end of the spar. Both cable falls have
    # daylight through the slot; the free end is hitched to the cross pin.
    for s in SIDES:
        _timber(m,(428,14*s,529),(526,12*s,551),13,7,tip=.88)
        _timber(m,(-201,s*11,409),(-213,s*7,451),10,7)
    for x,y,z,r in ((-174,35,416,5), (201,21,486,5.8), (431,20,528,3.5),
                    (504,18,548,3.9), (-211,12,444,3.4)):
        _axle(m,IRON,x,z,[(-y-2,r*.7),(-y,r),(y,r),(y+2,r*.7)],12)
    _block(m,-211,444,15)
    _block(m,504,548,15)
    _block(m,504,312,12)
    # The outer lead enters from the winch, over the head and down to the
    # moving block. Return on the inner side to the dead end of the purchase.
    _running_rope(m,[(-210.4,0,119),(-226,0,442),(-225,0,450),(-220,0,456),
                     (-213,0,459),(501,0,563),(509,0,562),(516,0,557),
                     (519,0,550),(516,0,311),(514,0,305),(510,0,301),
                     (504,0,300),(498,0,301),(494,0,305),(492,0,311),(491,0,537)])
    _axle(m,IRON,491,536,[(-16,3),(16,3)])
    m.line(IRON,[(504,-6,305),(504,-7,292),(504,-4,286),
                 (504,4,286),(504,7,292),(504,6,305)],2.3)
    # Square lashings at the scarf and at the two bearings.
    for x0 in (-139,239,463):
        for j in range(4):
            x = x0+j*3.4
            z = 409+(x+211)*130/696
            half = 15.65-(x+211)*.0041
            w = 17.8 if x0==463 else 14.6-(x+211)*.0037
            m.line(WICKER,[(x,-w,z-4),(x,-w,z+half-3),(x,-w+3,z+half),
                           (x,w-3,z+half),(x,w,z+half-3),(x,w,z-half+3),
                           (x,w-3,z-half),(x,-w+3,z-half),(x,-w,z-half+3),(x,-w,z-4)],1.9)
    m.block((-6,0,413),(409,35,93))
    m.block((354,0,496),(325,32,87))
    m.block((263,0,357),(99,21,93))


def derrick(m):
    _feet(m)
    _windlass(m)
    _lamp_arm(m)
    _head(m)
    _bale(m)


BUILDERS = {41: derrick, 42: handcart, 43: tea_case}
