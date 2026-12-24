"""Shipyard working furniture, in local cm. The customer is on the -Y side."""

from math import cos, pi, sin, tau

from build_shuangjin_details import BLUE, BRASS, CLAY, DISK, IRON, LINEN, WOOD
from regions.shuangjin.d2.canework import _leg, _pull
from regions.shuangjin.d2.cartway_goods import _drawer, _pin, _turn


SIDES = (-1,1)
TOW, CANE, HIDE, END, OAK = 5, 9, 10, 11, 15


def _beam(m, start, end, side, depth, tile=WOOD, taper=1):
    """Bevelled rectangular stock, long axis along an arbitrary rake."""
    from mathutils import Vector

    a,b = Vector(start),Vector(end)
    w = (b-a).normalized()
    u = Vector((0,1,0)).cross(w)
    if u.length<.1:
        u = Vector((0,0,1)).cross(w)
    u.normalize()
    v = w.cross(u)
    rings = []
    for p,width in ((a,1),(b,taper)):
        x,y = side*width/2, depth*width/2
        s = .19*min(x,y)
        rings.append([tuple(p+i*u+j*v) for i,j in (
            (-x+s,-y),(x-s,-y),(x,-y+s),(x,y-s),(x-s,y),
            (-x+s,y),(-x,y-s),(-x,-y+s),
        )])
    m.loft(rings,tile)


def _wheel(m, cx, cy, cz, radius, band, thickness, mat):
    """Bent hoop, grain and eased edges carried through the full rotation."""
    rings = []
    for i in range(40):
        a = tau*i/40
        rings.append([(cx+(radius+r)*cos(a),cy+y,cz+(radius+r)*sin(a))
                      for r,y in ((-band,-thickness*.7),(-band*.82,-thickness),
                                  (band*.82,-thickness),(band,-thickness*.7),
                                  (band,thickness*.7),(band*.82,thickness),
                                  (-band*.82,thickness),(-band,thickness*.7))])
    m.loft(rings,mat,True)


def _thread(m, x, y, z, r, h, color):
    m.spin((x,y,z),(r*2,r*2,h),DISK,WOOD,16)
    m.spin((x,y,z+2),(3.2*r,3.2*r,h-6),
           [(.66,0),(.94,.1),(1,.4),(.93,.86),(.72,1)],color,16)
    for level,loop in ((.12,1.51),(.18,1.53),(.38,1.59),(.68,1.54)):
        m.cord([(x+loop*r*cos(i*tau/16),y+loop*r*sin(i*tau/16),z+2+(h-6)*level)
                for i in range(17)],.45,TOW,5)


def rope_jack(m):
    """A hand-cranked winding wheel, yarn supply and three-hole fairlead."""
    x,y,z = -22,-18,112
    for hand in SIDES:
        a = hand*72
        m.block((a,0,0),(15,84,8),WOOD,1)
        m.block((a,9,5),(11,14,60))
        for side in SIDES:
            _beam(m,(a,side*34,7),(a,9,48),7,9)
            m.block((a,side*33,7),(15.6,9,3.5),IRON)
        m.block((0,hand*18,13),(188,9,12))
        _pin(m,a,-22.2,18,2)
    m.block((x,8,19),(14,16,111))
    m.block((x,8,123),(16,18,5),HIDE)
    for hand in SIDES:
        _beam(m,(x,10,102),(x+hand*57,10,19),8,9)
        m.block((x+hand*57,0,17),(12,41,9))
    _turn(m,(x,-36,z),(x,21,z),[(0,4.7),(.04,6),(.24,6),(.25,8),(.31,8),(.32,5),(1,5)],
          IRON,14)
    _turn(m,(x,-29,z),(x,-9,z),[(0,12),(.11,14),(.19,11),(.86,11),(.98,13),(1,11)],WOOD,18)
    for i in range(10):
        a = tau*i/10+.12
        def spoke(r):
            return x+r*cos(a),y,z+r*sin(a)
        _beam(m,spoke(8),spoke(61),5.1,6,taper=.84)
        _pin(m,spoke(60)[0],y-4,spoke(60)[2],1.21)
        if i%2==0:
            _turn(m,spoke(57),(spoke(57)[0],y-10,spoke(57)[2]),
                  [(0,2.1),(.89,2.1),(1,1.6)],WOOD,10)
    _wheel(m,x,y,z,60,3.4,4.2,WOOD)
    _wheel(m,x,y,z,62.8,1.3,2.9,HIDE)
    for dr in (-2,-.3,1.4):
        _wheel(m,x,y-5,z,57+dr,1,1.27,LINEN)
    _beam(m,(x,-32,z+1),(x+19,-32,z-15),6.3,3,IRON)
    _turn(m,(x+18,-31,z-14),(x+18,-42,z-14),
          [(0,2.2),(.19,2.5),(.24,3.3),(.88,3.1),(1,2.2)],CANE,10)
    # Cantilevered comb and twine spindle shelf to the right of the wheel.
    m.block((72,10,57),(8,10,79))
    m.block((72,0,61),(40,54,6))
    m.block((72,-3,124),(29,40,6))
    for i,color in enumerate((BLUE,TOW,LINEN)):
        x0 = 60+i*12
        _thread(m,x0,-5,66.8,3.6,27,color)
        m.cord([(x0,-5,90),(x0,-17,125),(x0,-18,133)],.68,LINEN,6)
        m.spin((x0,-17,129),(5,5,9),DISK,BRASS,10)
    m.cord([(83,-17,134),(72,-17,134),(60,-17,134),
            (48,-21,128),(36,-23,116),(33,-23,103)],1.43,TOW,8)
    m.hulls += [((a,0,0),(15,84,8)) for a in (-72,72)]
    m.hulls += [((0,0,8),(182,43,53)), ((-22,-10,56),(111,44,105)),
                ((72,0,61),(38,46,74)), ((-22,-18,158),(71,16,15))]


def _rib_stock(m, x, y, z, size, mat):
    """Bend a clear length around the same sweep as the skiff's bilge."""
    rings = []
    for i in range(-13,14):
        a = i*pi/32
        rings.append([(x+(size+dz)*sin(a),y+b,z+size-(size+dz)*cos(a))
                      for b,dz in ((-3,2.7),(3,2.7),(3,-2.7),(-3,-2.7))])
    m.loft(rings,mat)


def bench(m):
    """A pegged bench with a stack of steam-bent ribs and a go-bar clamp."""
    m.block((0,0,80),(232,86,8),WOOD,1.13)
    for side in SIDES:
        x = side*90
        m.block((x,0,0),(17,79,9),WOOD,1.1)
        m.block((x,0,73),(19,83,8))
        for hand in SIDES:
            y = hand*29
            _beam(m,(x,y,7),(x-3*side,y,76),12,10,taper=.87)
            m.block((x,y,9),(12.5,11,3.8),IRON)
            _pin(m,x,y-4.7,17,1.4,IRON)
            _beam(m,(x,y,39),(x-35*side,y,77),8,6)
            _pin(m,side*107,-42.55 if hand<0 else 43.53,83.8,1.56)
        m.block((0,side*26,18),(202,7.8,10))
        for u in (-85,-76,76,85):
            _pin(m,u,-29.56 if side<0 else 30.53,23,1.41)
        for u in (-95,95):
            m.block((u,side*41.7,80.5),(29,2.62,6.5),OAK,.42)
    for i in range(5):
        m.block((0,(i-2)*14,27),(177,13.6,4.4))
    for i in range(3):
        _rib_stock(m,-3,i*11-20,33.8,52-i*3.5,WOOD if i else OAK)
    for i in range(3):
        m.block((3,22,31.2+6.7*i),(149,11,6.76),WOOD,.67)
    # A row of fine dovetail keys just below the benchtop. All stock
    # on the top surface itself belongs to the separately placed service.
    m.block((0,-31,69),(163,9,11))
    for i in range(7):
        x = (i-3)*21
        for hand in SIDES:
            _beam(m,(x,-35.8,74.2),(x+hand*3.7,-35.8,74.2+hand*4.2),4.8,1.9,HIDE)
        _pin(m,x,-36.5,74,1.03)
    for end in (-1,1):
        x = end*64
        m.block((x,-12,29),(8,9,40))
        m.block((x,-8,58),(9,39,6))
        _turn(m,(x,-23,43),(x,-23,72),[(0,3),(.13,3.3),(.18,2),(.86,2),(.91,3),(1,3)],IRON)
        m.cord([(x-6,-23,69),(x+6,-23,69)],1.3,BRASS)
    m.hulls += [((x,0,0),(17,79,79)) for x in (-90,90)]
    m.hulls += [((0,0,18),(176,64,61)),((0,0,79),(232,86,9))]


def _canvas(m, pts, width, color):
    """Closed strip draped over the pegs. Sewn side hems follow each fold."""
    # The path runs down the face of the stand, then over the roller.
    rings = []
    for i,(y,z) in enumerate(pts):
        a,b = pts[max(0,i-1)],pts[min(len(pts)-1,i+1)]
        u,v = b[0]-a[0],b[1]-a[1]
        length = (u*u+v*v)**.5
        rings.append([(x,y+offset*v/length,z-offset*u/length)
                      for x,offset in ((-width/2,-.58),(width/2,-.58),
                                       (width/2,.58),(-width/2,.58))])
    m.loft(rings,color)
    for hand in SIDES:
        m.cord([(hand*width/2,y,z) for y,z in pts],.83,TOW,7)


def sail_rack(m):
    """A bolt under tension in front, two ready for the yard behind it."""
    for hand in SIDES:
        x = hand*73
        m.block((x,0,0),(15,74,9),WOOD,1.16)
        _beam(m,(x,11,7),(x,11,187),10,12,taper=.76)
        m.block((x,11,181),(11,13,6),OAK)
        _beam(m,(x,-30,8),(x,11,117),6.4,9)
        _beam(m,(x,29,7),(x,11,94),6,9)
        m.block((x,11,11),(11,13,6),IRON)
        for z in (54,110,164):
            m.block((x,5,z-6),(10.2,28,12),WOOD,.63)
            m.block((x,-9,z-4),(9,1.8,8),HIDE,.29)
            _pin(m,x,-9.6,z,2)
        m.hulls += [((x,0,0),(15,73,9)),((x,4,9),(10,17,178))]
    for h in (22,176):
        m.block((0,11,h),(145,11,7))
        m.block((0,5.5,h+1),(130,3,4),OAK)
    for i,(h,tone) in enumerate(((54,BLUE),(110,TOW),(164,LINEN))):
        # Distinct diameters and end laps. Grain on the roller turns
        # across the warp rather than following the two support posts.
        radius = (13,17,12)[i]
        _turn(m,(-83.5,0,h),(83.5,0,h),
              [(0,3),(.02,4),(.98,4),(1,3)],WOOD,14)
        _turn(m,(-63,0,h),(63,0,h),
              [(0,radius-2),(.025,radius),(.975,radius),(1,radius-1.7)],tone,26)
        for hand in SIDES:
            a = hand*63
            for rad in (.53,.75,.88):
                _turn(m,(a-.84,0,h),(a+.84,0,h),
                      [(0,rad*radius),(1,rad*radius)],TOW if i!=1 else WOOD,18)
            _turn(m,(hand*64,0,h),(hand*68,0,h),
                  [(0,6.5),(.24,8),(.83,8),(1,6.5)],BRASS,16)
            x = hand*48
            if i!=2:
                _turn(m,(x-2.4,0,h),(x+2.4,0,h),[(0,radius+.4),(1,radius+.4)],HIDE,20)
                m.cord([(x,-radius,h+2),(x-5,-radius-1.6,h-2),
                        (x-7,-radius-1,h-7),(x+1,-radius,h-3),
                        (x+5,-radius-2,h-9)],1.13,TOW)
    _canvas(m,[(0,175),(-8,172),(-12,166),(-13,156),(-14,145),(-19,128),
               (-22,110),(-20,102),(-18,93),(-19,83),(-21,76)],75,LINEN)
    for i in range(10):
        x = -34+i*7.5
        _beam(m,(x,-20,78),(x+1.4,-22,73.4),1.4,1.66,HIDE)
    # Three short cores on the bottom ledge, in front of the poll roller.
    m.block((0,-7,17),(146,51,4.8))
    for i in range(3):
        _turn(m,(-40,-20+9*i,25),(34,-20+9*i,25),[(0,4),(1,4)],OAK if i==1 else WOOD)
    m.hulls += [((0,-3,17),(144,50,157))]


def _float(m, a, b, tile):
    _turn(m,a,b,[(0,1.46),(.1,2.8),(.24,3.56),(.78,3.56),
                 (.9,2.67),(1,1.46)],tile,10)


def net_stand(m):
    """A saddle of wet mesh on a low horse. Lift one corner on the horn."""
    for hand in SIDES:
        x = hand*77
        m.block((x,0,0),(16,90,8),WOOD,1)
        _beam(m,(x,0,3),(x,0,196),10,11,taper=.71)
        m.block((x,0,8),(13,13,7),IRON)
        for side in SIDES:
            _beam(m,(x,side*37,7),(x,0,65),9,8)
            m.block((x,side*31,6),(16,8,3),HIDE,.28)
        for h in (78,132,176):
            m.cord([(x,-18,h),(x,10,h)],2.16,WOOD,9)
            m.cord([(x,-17,h),(x,-20,h)],2.83,BRASS,9)
        m.hulls += [((x,0,0),(14,88,9)),((x,0,9),(9,17,184))]
    for h in (21,177):
        m.block((0,0,h),(176,9,9),WOOD,.82)
        for side in SIDES:
            _pin(m,side*77,-4,h+4.4,1.97,IRON)
    # Interleave the two nets of twine. Offset the vertices in every
    # other row by half a pitch and sag both the footrope and headrope.
    def point(i,j):
        u,v = i/14,j/18
        return ((u-.5)*137,-13-11*sin(u*pi)*sin(pi*v),
                44+124*v+6*u-19*sin(pi*u)*(1.16-.31*v)+12*u**6*(1-v))
    for hand in SIDES:
        for k in range(-18,33,2):
            nodes = [point(k+hand*j,j) for j in range(19) if 0<=k+hand*j<=14]
            if len(nodes)>1:
                m.cord(nodes,.82,TOW if hand<0 else LINEN,5)
    for i in (0,14):
        side = 1 if i else -1
        m.cord([point(i,j) for j in range(19)],1.46,HIDE,7)
        for j,h in ((0,78),(10,132),(18,176)):
            m.cord([point(i,j),(side*78,-14,h-3),(side*80,-15,h+2),
                    (side*73,-15,h+3),point(i,j)],1.11,TOW,6)
    for j in (0,18):
        m.cord([point(i,j) for i in range(15)],1.37,TOW,7)
        for i in range(1,14,2):
            a,b = point(i-.55,j),point(i+.55,j)
            _float(m,a,b,(OAK if i%3 else CLAY) if j else IRON)
    # A pair of spare shuttles hanging from the last projecting peg.
    for i,sgn in enumerate(SIDES):
        x = sgn*76
        m.cord([(x,-18,132),(x+4,-18,120),(x,-19,114),(x-3,-18,124),
                (x,-18,132)],.79,TOW,6)
        _beam(m,(x,-19,116),(x+3,-22,89),3,5,WOOD)
    m.hulls += [((0,-10,21),(150,24,160))]


def chandler(m):
    """A brass-bound counter with twelve labelled drawers and a block rail."""
    for side in SIDES:
        for hand in SIDES:
            _leg(m,side*76,hand*31,91,9)
        m.block((side*74,0,12),(7,62,77))
        for i in range(5):
            m.block((side*78,(i-2)*11,15),(3,10.77,71),OAK)
    m.block((0,0,12),(156,68,7))
    m.block((0,28,18),(149,7,71))
    for i in range(4):
        x = (i-1.5)*34
        for j in range(3):
            z = 20+16*j
            _drawer(m,x,-30,z,32,14.7)
            m.block((x,-12,z+1),(31,36,11),WOOD,.46)
            m.block((x+11,-33.32,z+4),(6,1,7),TOW,.26)
            for k in range(2+i%2):
                m.block((x+10+1.35*k,-34,z+6),(.53,1.13,3.6),IRON,.11)
    for j in range(4):
        m.block((0,-27,18+16*j),(143,14,2))
    for i in range(-2,3):
        m.block((34*i,-27,18),(2.3,14,50))
    for side in SIDES:
        m.block((0,side*30,81),(148,8,9))
        m.block((0,side*34,86),(159,6,6),OAK,.47)
        for x in (-67,0,67):
            _pin(m,x,-33.7 if side<0 else 34.6,84,1.6)
    for i in range(-4,5):
        x = 14*i
        _turn(m,(x,-34,75),(x,-29,75),[(0,2.51),(1,2.51)],BRASS)
        m.block((x,-29,71),(1.9,7,11),IRON,.23)
        m.cord([(x,-34,75),(x,-37,72),(x+2,-37,69),
                (x+4,-34,70),(x+3,-34,73)],.76,BRASS,7)
    # Keep the entire top clear for the sample blocks and the receipt.
    m.block((0,0,89),(168,77,7),WOOD,1)
    m.block((0,0,87),(163,72,3),HIDE,.38)
    m.hulls += [((0,0,12),(158,70,77)),((0,0,89),(168,77,7))]
    for x in (-76,76):
        m.hulls.append(((x,0,0),(9,70,17)))


def box_bed(m):
    """A new blanket over an old drawer bed, lapped round the lower edge."""
    for hand in SIDES:
        x = hand*86
        for end in SIDES:
            _leg(m,x,end*44,37,10)
        m.block((x,0,10),(10,87,29))
        m.block((x,0,38),(11,101,7),OAK)
        m.block((0,hand*42,11),(174,7,29))
    m.block((0,0,36),(190,103,8))
    for i in range(3):
        x = 54*(i-1)
        m.block((x,-45,13),(50,6,21))
        m.block((x,-48.2,15),(45,1.8,16),OAK,.46)
        _pull(m,x,-49,24)
    # Two stitched ticking pads. Darker piping closes the foot while
    # the pillow and an unrolled length of shirt linen separate the head.
    m.block((0,0,43.6),(178,94,9),LINEN,1.7)
    m.block((22,1,52.4),(127,96,10),BLUE,1.9)
    for side in SIDES:
        m.cord([(-41,side*47.7+1,57),(82,side*47.7+1,57)],1.14,TOW)
        m.cord([(-43,side*46.83,48),(80,side*46.83,48)],.86,LINEN)
    m.block((-39,0,61.7),(18,92,5),LINEN,1)
    for x in (-42,-37):
        m.block((x,0,66.3),(2.1,90,.67),TOW,.22)
    m.spin((-66,0,52.1),(36,68,21.9),
           [(.61,0),(.88,.11),(1,.39),(.96,.7),(.76,.94),(.44,1)],LINEN,28)
    for hand in SIDES:
        _turn(m,(-66,hand*28,63),(-66,hand*31,63),
              [(0,8.1),(.28,9),(.93,8.9),(1,7.5)],BLUE,16)
    m.block((60,0,61.8),(32,91,5.4),OAK,1.1)
    for i in range(11):
        y = 7.5*(i-5)
        m.cord([(43.3,y,64.5),(45,y,67),(77,y,67),(79,y,63.2)],.98,TOW,6)
    m.hulls += [((0,0,0),(177,94,45)),((0,0,43),(177,94,17)),
                ((-65,0,59),(36,57,14))]


BUILDERS = {
    "SM_Int_Furniture_60": rope_jack,
    "SM_Int_Furniture_61": bench,
    "SM_Int_Furniture_62": sail_rack,
    "SM_Int_Furniture_63": net_stand,
    "SM_Int_Furniture_64": chandler,
    "SM_Int_Furniture_65": box_bed,
}
