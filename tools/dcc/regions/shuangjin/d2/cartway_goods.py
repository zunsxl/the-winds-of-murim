"""Cartway stock, tools and working furniture. Studio face -Y, dimensions in cm.

The drawers and hopper lips face the customer. At the loom the weaver
sits between the treadles, behind the cloth beam. All fittings belong to
their bench and travel with it. These are static interiors.
"""
from math import cos, pi, sin, tau

from build_shuangjin_details import (
    BLUE, BRASS, CLAY, DISH, DISK, IRON, JADE, LINEN, WOOD,
)
from regions.shuangjin.d2.canework import _ring, _strap

SIDES = (-1, 1)
RICE_PAPER, BUFF, RULED, DYED = 4, 5, 6, 7
THONG, RICE, OILED = 10, 13, 15


def _turn(m, start, end, profile, tile, sides=12):
    """Turn a spindle about the line between its bearings."""
    from mathutils import Vector

    a, b = Vector(start), Vector(end)
    axis = (b-a).normalized()
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    points = [cos(i*tau/sides)*u+sin(i*tau/sides)*v for i in range(sides)]
    m.loft([[tuple(a+t*(b-a)+r*p) for p in points] for t, r in profile], tile)


def _pin(m, x, y, z, r, metal=BRASS):
    _turn(m, (x,y,z), (x,y-r*.62,z), [(0,r),(.68,r),(1,r*.78)], metal)


def _drawer(m, x, y, z, w, h):
    """The back of the face sits 2 cm behind the pull."""
    m.block((x,y,z), (w,4,h), WOOD, .62)
    m.block((x,y-2,z+2.1), (w-4.6,1.5,h-4.2), OILED, .47)
    m.block((x,y-2.9,z+h*.42), (13.7,1.25,5.1), IRON, .49)
    for hand in SIDES:
        _pin(m, x+hand*5.2, y-3.32, z+h*.42+2.55, 1.04)
    m.cord([(x-4,y-3.1,z+h*.42+2.6), (x-4,y-5,z+h*.42+1),
            (x-2.8,y-5.4,z+h*.42-.5), (x+2.8,y-5.4,z+h*.42-.5),
            (x+4,y-5,z+h*.42+1), (x+4,y-3.1,z+h*.42+2.6)], .69, BRASS)


def _stock(m, x, y, z, index):
    """A loose mound with the downhill face already scooped away."""
    tile = (RICE, BUFF, BUFF, RICE)[index]
    rings = []
    for scale, height in ((1,-17), (1,-4), (.86,1), (.52,6), (.27,8.1), (.09,8.8)):
        row = []
        for j in range(24):
            a = tau*j/24
            shape = (.52*(1+abs(cos(2*a))))**-.30
            u = scale*shape*cos(a)
            v = scale*shape*sin(a)
            dip = (1.5*cos(3*a+index)+.62*cos(7*a+1.2)+4*v)*scale
            row.append((x+33.5*u+(1-scale)*(index-1)*3.7, y+21.7*v,
                        z+height+(dip if height>=-4 else 0)))
        rings.append(row)
    first = len(m.faces)
    m.loft(rings, tile)
    # Keep the scale of the grain independent of the size of the bin.
    # Unroll each sector onto the bank above the garnish on the rice
    # tile, with the long axis of the chart along the mound's contour.
    from mathutils import Vector
    from random import Random
    rng = Random(257+index)
    seed = []
    for i in range(first, len(m.faces)):
        a,b,c = (Vector(m.verts[k]) for k in m.faces[i])
        side = (b-a).normalized()
        normal = (b-a).cross(c-a).normalized()
        up = normal.cross(side)
        if tile == RICE:
            metrics = [((p-a).dot(side), (p-a).dot(up)) for p in (a,b,c)]
            lo = min(u for u,v in metrics)
            sx = min(43, 444/max(.1,max(u for u,v in metrics)-lo))
            sy = min(38, 121/max(.1,max(v for u,v in metrics)))
            m.face_uvs[i] = [((546+sx*(u-lo))/2048, (488-sy*v)/2048) for u,v in metrics]
        if normal.z>.57:
            seed.append((a,b,c,side,up))
    for i in range(60):
        a,b,c,side,up = rng.choice(seed)
        u,v = rng.uniform(.12,.55), rng.uniform(.08,.42)
        p = a*(1-u-v)+u*b+v*c
        angle = rng.random()*tau
        along = (side*cos(angle)+up*sin(angle))*(.52 if tile==RICE else .33)
        _turn(m,p-along,p+along,[(0,.124),(.51,.249),(1,.115)],
              RICE_PAPER if tile==RICE else BUFF, 4)


def _ticket(m, x, y, z, marks):
    """Duplicate tally staves, each pair with a different edge cut."""
    m.block((x,y,z-13), (11,1.55,15), BUFF, .23)
    m.block((x,y-.81,z-11.6), (8,.4,12.2), RICE_PAPER)
    _pin(m, x, y-1, z-.5, 1.04, IRON)
    for j in range(marks):
        px = x+(j-(marks-1)*.5)*1.63
        m.block((px,y-1.09,z-9.9), (.78,.42,5.6), THONG)
    m.block((x,y-1.11,z-3.78), (6.5,.39,.7), CLAY)


def grain_stand(m):
    """Low scale drawers, raked bins and a lidded rack of reserved grain."""
    for hand in SIDES:
        x = hand*72
        for y, h in ((-40,63), (48,209)):
            m.block((x,y,0), (9,9,h))
            m.block((x,y,3), (10.3,10.3,4.8), IRON)
        m.block((x,2,11), (8,93,37))
        m.block((x,27,49), (8,44,72))
        m.block((x,27,121), (8,44,32))
        m.block((x,26,159), (6.4,43,49))
        m.block((x,7,158), (7.3,6,50))
        _pin(m, x, 4.2, 168, 1.9)
        _pin(m, x, 4.2, 201, 1.9)
    for z, d, y, h in ((9,95,2,6), (45,96,2,6), (100,51,27,5),
                       (152,54,27,6), (207,56,26,6)):
        m.block((0,y,z), (158,d,h), WOOD, .8)
    m.block((0,49,12), (140,5,196))
    m.block((0,-3,14), (139,75,31))
    for i in range(3):
        _drawer(m, (i-1)*45.5, -42-(1.6 if i==2 else 0), 15.35, 44.4, 28.7)
    # Two elevations let the shopkeeper ladle from the back row
    # without leaning over a customer's measure.
    for row,(y,z) in enumerate(((-23.5,78), (25,131))):
        m.block((0,y,z-23), (149,48,7))
        m.block((0,y+22.8,z-23), (149,4,28))
        for x in (-73.5,0,73.5):
            m.block((x,y,z-26), (4.6,47,30))
        for side in range(2):
            x = (side-.5)*73.5
            _stock(m, x, y, z, 2*row+side)
        m.block((0,y-21,z-27), (152,4,27))
        m.block((0,y-21.6,z-2), (157,5.7,4.7))
        m.block((0,y-23.2,z-21), (151,2.7,3.9), THONG)
        for s in SIDES:
            _ticket(m, 51*s, y-24.9, z+.2, row*2+(1 if s<0 else 2))
            _pin(m, s*72, y-23.2, z-8, 2.1)
    # Scooped hand measure, the long handle resting in the rice.
    m.spin((-37,-31,84.7), (24,20,10), DISH, OILED, 20)
    _turn(m, (-29,-30,91.7), (-11,-18,101.7),
          [(0,1.86),(.18,1.74),(.86,1.2),(.96,1.7),(1,1.19)], WOOD)
    for x,w,h,color in ((-44,41,43,LINEN), (-3,37,38,BUFF), (39,43,45,LINEN)):
        m.spin((x,26,157.9), (w,36,h),
               [(.81,0),(.96,.06),(1,.31),(.95,.61),(.81,.71),
                (.23,.85),(.25,.91),(.42,.965),(.4,1),(.29,.98),(.17,.91)], color, 20, .078)
        m.hoop((x,26,157.9+h*.878), (w*.119,4.18), 1.55, DYED)
        m.cord([(x,21.9,158+h*.88),(x-2,13,158+h*.75),
                (x+1,9,158+h*.69),(x+2,7,158+h*.48)], .87, DYED)
    m.block((0,2.7,159), (151,4.9,6))
    m.hulls += [((0,3,0),(152,98,81)), ((0,25,81),(150,51,132))]


def steelyard(m):
    """Hanging pan, knife edge, an off-centre sliding weight and its spares."""
    m.block((0,0,0), (76,36,4.4), WOOD, .75)
    m.block((0,0,4.3), (72,32,1.42), THONG, .29)
    x, y = -7, -3
    m.block((x,11,5.5), (14,10,5.8))
    m.block((x,11,8), (6,6.4,68))
    m.block((x,2.6,73), (7,23,5.65))
    for hand in SIDES:
        m.cord([(x+hand*2,11,28),(x+hand*13,11,8),(x+hand*17,11,5.4)], 1.6, WOOD)
        m.block((x+hand*3.42,6.3,73.2), (.8,2.5,5), BRASS)
    _turn(m, (x,11,59), (x,-1.3,74), [(0,1.85),(1,1.96)], WOOD)
    m.block((x,-8,73.4), (7.8,2.4,5.6), BRASS)
    m.cord([(x-1,y,73.2),(x-1,y,68),(x+1,y,67.3),(x+1,y,73.3)], .62, IRON)
    m.hoop((x,y,64.2), (3.42,4.15), .73, BRASS, True)
    # A graduated hardwood beam with a brass shoe, ferrule and pointer.
    def height(u):
        return 61+.052*(u-x)

    _turn(m, (-30,y,height(-30)), (36,y,height(36)),
          [(0,1.9),(.04,2.27),(.39,1.67),(.98,1.12),(1,1.26)], WOOD, 16)
    for u,r,length in ((-29,2.43,3),(-23,2.34,1.75),(x,2.05,3.1),(34,1.52,3)):
        _turn(m, (u-length*.5,y,height(u-length*.5)), (u+length*.5,y,height(u+length*.5)),
              [(0,r),(1,r)], BRASS)
    for j in range(19):
        u = -2+1.82*j
        _pin(m, u, y-1.552+.02576*j, height(u), .46 if j%5==0 else .25, RICE_PAPER)
    _turn(m, (x,y-3,61), (x,y+3,61), [(0,.86),(1,.86)], IRON)
    pan_x, pan_z = -23, 19.4
    m.spin((pan_x,y,pan_z), (26.5,26.5,6.2), DISH, BRASS, 36)
    m.hoop((pan_x,y,pan_z+6.1), (13.1,13.1), .56, IRON)
    m.hoop((pan_x,y,56.4), (1.75,2.9), .55, BRASS, True)
    for i in range(3):
        a = i*tau/3+pi/2
        bx, by = pan_x+12.8*cos(a),y+12.8*sin(a)
        m.cord([(pan_x,y,54.1),(pan_x+1.8*cos(a),y+1.8*sin(a),51),
                (bx,by,pan_z+6.1)], .32, THONG)
        m.spin((bx,by,pan_z+5.7), (1.81,1.81,1.4), DISK, BRASS, 8)
    u = 18
    m.hoop((u,y,height(u)-2.45), (1.8,4.1), .62, BRASS, True)
    m.cord([(u-.94,y,56.1),(u,y,44.8),(u+1.34,y,56.1)], .57, THONG)
    for u,v,z,n,h in ((18,y,29.4,11.7,17), (28,7.6,5.7,11,14), (15,8,5.7,8,11)):
        m.spin((u,v,z), (n,n,h),
               [(.83,0),(1,.09),(.98,.26),(.73,.69),(.52,.78),
                (.48,.86),(.59,.9),(.56,.98),(.39,1)], IRON, 16, .045)
        m.spin((u,v,z+h*.175), (n*1.02,n*1.02,1.37), DISK, BRASS, 16)
        m.hoop((u,v,z+h+.68), (1.45,1.95), .47, BRASS, True)
    m.hulls += [((0,0,0),(75,35,5.6)), ((x,11,5.6),(7,7,72)),
                ((-23,y,19.4),(26,26,6)), ((3,y,58),(65,4,6))]


def _flask(m, x, y, z, w, h, tile, tall):
    """Turned foot, soft shoulder, lip and a visible hollow neck."""
    neck = .21 if tall else .58
    shoulder = .72 if tall else .803
    profile = [(.45,0),(.49,.035),(.48,.09),(.72,.18),
               (.98,.36),(1,.49),(.95,.59),(.71,.65) if tall else (.847,.69),
               (neck+.095,shoulder), (neck,.9), (neck+.07,.968),
               (neck+.07,1), (neck-.026,1), (neck-.08,.925),
               (neck-.05,shoulder), (.55,.54)]
    m.spin((x,y,z), (w,w,h), profile, tile, 24, .023 if tall else 0)
    for r, a in ((.49,.06),(neck+.07,.981)):
        _ring(m, (x,y,z+h*a), w*r*.5, .76, .47, BRASS, 20)


def porcelain_rack(m):
    """Fitted porcelain case. A single landscape spans the four rear panels."""
    w, d = 172, 55
    for x in (-78,78):
        for y in (-21,21):
            m.block((x,y,0), (8.5,8.5,232), WOOD, .69)
            m.block((x,y,2), (9,9,6), IRON)
            m.block((x,y,7), (9.35,9.35,2), BRASS)
        for z in (58,112,165,225):
            m.block((x,0,z), (7.3,41,6.5))
            _pin(m, x, -24.9, z+2.3, 1.77)
    m.block((0,0,11), (w-5,d-5,7))
    m.block((0,.5,17), (150,41,42))
    for hand in SIDES:
        for z in (18.2,37.8):
            _drawer(m, 36.55*hand, -19.22, z, 72.3, 18.25)
    # Lacquered mounting, separated by fine vertical battens. Do not
    # lay a duplicate portion of the panorama behind adjacent flasks.
    for j in range(4):
        x = 37*(j-1.5)
        m.block((x,23,61), (36.7,3.45,168), -8-j)
    for x in (-37,0,37):
        m.block((x,20.8,61), (1.19,2.25,167))
    for z in (57,109,163,230):
        m.block((0,0,z), (w,d,6))
        m.block((0,-25.6,z+1.1), (w-2,4.1,3.4), OILED)
        m.block((0,-26.8,z+1.8), (w-5,2.1,.83), BRASS)
    # The sales lamp rests on the unbroken cap, 37 cm right of centre.
    for x in (-30,46):
        m.block((x,-2,114.8), (5.6,44,49))
        m.block((x,-18.7,114.9), (6.6,10,4.81))
    for x in (-39,39):
        m.block((x,0,169), (5.7,45,62))
        m.block((x,0,223), (18,46,7))
        for sign in SIDES:
            m.cord([(x,-20,212),(x+sign*7,-20,220),(x+sign*19,-20,227),
                    (x+sign*29,-20,230)], 2.43, WOOD)
            _pin(m, x+sign*4, -22.91, 225, 1.36)
    for x in (-74,74):
        for z in (99,152,216):
            u = x*.78
            _turn(m,(x,-20,z-9),(u,-20,z+11),[(0,2.3),(1,2.3)],WOOD,8)
    # Tea bowls nest at the bottom. The top course holds two smaller
    # sauce flasks either side of the large repair sample in the middle.
    for x,n,tile in ((-56,4,JADE),(-19,3,1),(48,2,CLAY)):
        for i in range(n):
            m.spin((x,-1,62.9+3.66*i), (29,29,12.8), DISH, tile, 16)
        m.spin((x,-1,66.25+3.66*(n-1)), (12,12,.83), DISK, 2, 16)
    _flask(m, 14,1,62.9,26.7,37,CLAY,False)
    for x,y,z,w0,h,color,slim in (
            (-51,-2,114.9,29,40,JADE,True), (6,-3,114.9,38.5,42,CLAY,False),
            (60,-.5,114.9,17,31,1,True), (-59,-3,168.9,25,34,CLAY,False),
            (-1,-2,168.9,39,54,JADE,True), (56,-3,168.9,24,42,1,True)):
        _flask(m,x,y,z,w0,h,color,slim)
    m.hulls += [((0,0,0),(165,50,63)), ((0,0,63),(165,49,167)),
                ((0,0,230),(w,d,6))]


def _mended(m, x, y, z):
    """A stepped fracture passes under three bowed repair cramps."""
    side, height = 15.4, 19
    m.spin((x,y,z), (side*2,side*2,height), DISH, JADE, 48)
    m.spin((x,y,z+5.24), (14.4,14.4,.84), DISK, 2, 40)
    m.hoop((x,y,z+height*.987), (15.18,15.18), .33, BRASS)
    # Interpolate the actual turned section, keeping the fine line
    # on the glaze even across the flare at the foot.
    def face(h, angle, along=0, rise=0):
        for (ra,a),(rb,b) in zip(DISH,DISH[1:]):
            if a<=h<=b:
                radius = side*(ra+(rb-ra)*(h-a)/(b-a))+rise
                a0 = angle+along/radius
                return x+radius*sin(a0),y-radius*cos(a0),z+h*height
        raise ValueError('Outside the bowl')
    path = [( .17,-.25), (.26,-.16), (.36,-.21),
            ( .48,-.05), (.53,-.06), (.60,.038),
            ( .74,-.02), (.85,.064), (.92,.055), (.99,.119)]
    m.cord([face(h,a) for h,a in path], .118, IRON, 6)
    for h,a in (path[2], path[5], path[8]):
        m.cord([face(h,a,dx,lift) for dx,lift in ((-2.3,-.57),(-2.3,.44),
                (-1.78,.66),(0,.76),(1.78,.66),(2.3,.44),(2.3,-.57))], .275, BRASS)
        for hand in SIDES:
            p, q = (face(h,a,hand*2.3,dr) for dr in (-.24,.23))
            _turn(m, p, q, [(0,.6),(1,.46)], IRON)


def potters_bench(m):
    """Bowl on a padded board, a fine hand drill and a few loose cramps."""
    m.block((0,0,0), (78,36,3.8), WOOD, .72)
    m.block((-17,0,3.65), (39,34,2.39), BLUE)
    m.block((-17,0,5.9), (34,34,1.36), DYED)
    m.hoop((-17,0,8.04), (8.24,8.24), 1.62, THONG)
    _mended(m,-17,0,7.16)
    for x in (-33.57,-.43):
        m.block((x,0,6.98), (.63,32,.43), BUFF)
    # Slip pot and two brushes. The brush heels meet the base of
    # the pot, with their working ends kept clear of the repair.
    m.spin((27,7,3.67), (13.7,13.7,12.2),
           [(.8,0),(.93,.12),(.97,.71),(1,.91),(1,1),
            (.86,1),(.78,.89),(.77,.13)], CLAY, 20)
    m.hoop((27,7,14.36), (6.71,6.71), .49, BRASS)
    for i,(x,y,h) in enumerate(((33,4,39),(22,9,34))):
        base = (27+i,7,5.12)
        tip = (x,y,h)
        _turn(m, base, tip, [(0,.89),(.52,.79),(.82,.98),(.9,.94)], WOOD)
        _turn(m, base, tip, [(.81,1.21),(.84,1.36),(.9,1.34)], BRASS)
        _turn(m, base, tip, [(.89,1.12),(.94,1.4),(.994,.47),(1,.16)], 5)
    # A small drill on two notched blocks. Turn the brass ferrule
    # separately so the hardened bit can be removed to resharpen it.
    for x in (12,28):
        m.block((x,-9,3.69), (4.2,8.6,3.52), OILED)
    a, b = (3,-9,9.24), (36,-9,9.24)
    _turn(m,a,b,[(0,.23),(.02,.39),(.34,.61),(.78,.81)], IRON)
    _turn(m,a,b,[(.24,1.57),(.29,2.42),(.36,2.26),(.44,1.91),
                 (.71,2.03),(.88,2.34),(.95,3.19),(1,2.56)],WOOD,20)
    _turn(m,a,b,[(.25,2.29),(.29,2.69),(.32,2.42)],BRASS)
    _turn(m,a,b,[(.88,2.49),(.9,2.81),(.92,2.86)],BRASS)
    # Three ready dogs on the folded slip beside the repair.
    m.block((10,7,3.73), (13,14,.5), RULED)
    for i in range(3):
        x, y = 7+i*3.1, 7+(i-1)*1.33
        m.cord([(x+1.55,y-2.01,4.48),(x,y-2.21,4.48),(x-.38,y-1.53,4.48),
                (x-.38,y+1.52,4.48),(x,y+2.15,4.48),(x+1.55,y+2.01,4.48)],.31,BRASS)
    m.hulls += [((0,0,0),(78,36,4)), ((-17,0,4),(27,27,21.8)),
                ((27,7,4),(12,12,12))]


def _beam_roll(m, y, h, r, cloth, width):
    """Hardwood axle, wound cloth and binding at the ends of the web."""
    _turn(m,(-75,y,h),(75,y,h),
          [(0,2.6),(.03,3.48),(.098,4.77),(.9,4.77),(.95,3.6),(1,2.6)], WOOD, 16)
    _turn(m,(-width/2,y,h),(width/2,y,h), [(0,r-.46),(.01,r),(.99,r),(1,r-.46)], cloth, 22)
    for hand in SIDES:
        a = hand*(width/2-4.4)
        _turn(m,(a-1.22,y,h),(a+1.22,y,h),[(0,r+.22),(1,r+.22)],LINEN,22)
        a = hand*(width/2+1.24)
        _turn(m,(a-1.6,y,h),(a+1.6,y,h),
              [(0,r+1),(.15,r+2.33),(.85,r+2.33),(1,r+1)],WOOD,16)


def treadle_loom(m):
    """Two shafts through a suspended reed. Cloth rolls toward the weaver."""
    for hand in SIDES:
        x = hand*65
        m.block((x,0,0), (12,124,10), WOOD, .93)
        m.block((x,5,8), (9,12,200))
        m.block((x,50,8), (9,10,143))
        m.block((x,-47,8), (9,10,88))
        m.block((x,0,47), (8.5,113,8))
        m.block((x,6,195), (10,57,10))
        m.block((x,5,202), (11.8,14,12))
        for y,h in ((-47,90),(50,146),(5,189)):
            m.block((x,y,h), (10.4,12.7,3.4), IRON)
            _pin(m, x, y-6.29, h+1.57, 1.43)
        for y,h in ((-47,64),(50,113)):
            _strap(m,[(x,y,h),(x,6,h+57)], (1,0,0), 6.8, 8.3, fabric=WOOD)
        # Housed cheeks for the reed and the rollers of the lifting harness.
        m.block((x,-9,167), (8,27,7))
        m.block((x,15,183), (8,23,6))
    for y,h in ((-42,11),(48,18),(50,97),(5,201)):
        m.block((0,y,h), (138,8.5,9))
    _beam_roll(m, 50, 131, 8.65, LINEN, 103)
    _beam_roll(m, -47, 79, 10.3, BLUE, 100)
    for y,h in ((-19,171),(13,184)):
        _turn(m,(-73,y,h),(73,y,h), [(0,3.45),(1,3.45)], WOOD)
        for x in (-56,56):
            _turn(m,(x-1,y,h),(x+1,y,h),[(0,4.32),(1,4.32)], BRASS)
    # A ratchet, catch and handle on the cloth beam.
    for i in range(12):
        a = tau*i/12
        m.cord([(72,-47+2.5*sin(a),79+2.5*cos(a)),
                (72,-47+13*sin(a),79+13*cos(a))], 1.77, WOOD, 6)
    _turn(m, (70,-47,79),(74,-47,79),[(0,10.84),(1,10.84)], OILED, 16)
    _turn(m, (72,-47,88),(79,-47,88), [(0,1.3),(.18,2.7),(.92,2.5),(1,1.45)], BRASS)
    m.cord([(68,-21,51),(71,-22,57),(72,-32,74),(72,-37,78)],1.54,IRON)

    # Treadles rotate about the same pin. Their cords pull alternate
    # lower laths, while a loop over the roller lifts the other harness.
    _turn(m,(-68,43,16),(68,43,16),[(0,2.58),(1,2.58)],IRON)
    for hand in SIDES:
        y = 13+hand*6
        z = 116+hand*6
        x = hand*16
        treadle = 15+hand*6
        _strap(m,[(x,-63,treadle),(x,-28,treadle),(x,43,16)],
               (1,0,0), 12.5, 5.1, fabric=WOOD)
        m.block((x,-47,treadle+2.35), (11,28,1.3), THONG)
        for h in (z-34,z+29):
            m.block((0,y,h), (111,3.6,4.65))
        for side in SIDES:
            m.cord([(x,y,16), (x,y,33), (side*42,y,z-33)], .72, THONG)
        for i in range(19):
            u = (i-9)*5.24+hand*1.31
            m.cord([(u,y,z-31),(u,y,z-3),(u+.68,y,z),
                    (u,y,z+3),(u,y,z+30)], .27, LINEN, 4)
            m.cord([(u,y,z-3),(u-.62,y,z),(u,y,z+3)], .21, LINEN, 4)
            color = (LINEN if i in (1,17) else DYED if i%3==0 else BLUE)
            m.cord([(u,47,138.7),(u,y,z),(u,-19,97),
                    (u,-26,94.8)], .63, color, 5)
    for x in (-41,41):
        m.cord([(x,7,141),(x,9.37,184),(x,10,187.1),
                (x,13,188.13),(x,16,187.1),(x,16.65,184),(x,19,153)], .92, THONG)
    # Thin teeth run through the shed. The suspended frame beats the
    # last pass down to the rolled brocade at the front.
    for x in (-54,54):
        m.block((x,-19,82), (5.3,5.8,93))
    for z in (82,110):
        m.block((0,-19,z), (114,5.9,5.38))
    for i in range(39):
        x = (i-19)*2.62
        _turn(m,(x,-19,87),(x,-19,111),[(0,.51),(1,.51)],BUFF,4)
    path = [(-25.91,94.9),(-43,90.1),(-50,89.26),(-55,86.2),
            (-57.14,80),(-55.8,73),(-51,69.47),(-47,68.8)]
    _strap(m, [(0,y,z) for y,z in path], (1,0,0), 100, 1.22, fabric=BLUE)
    for hand in SIDES:
        _strap(m, [(hand*45.6,y,z) for y,z in path], (1,0,0), 2.57, 1.9, fabric=LINEN)
        _strap(m, [(hand*42.6,y,z) for y,z in path], (1,0,0), .82, 1.77, fabric=BUFF)
    # Boat shuttle set down on the web, with a linen pirn between the cheeks.
    for hand in SIDES:
        _strap(m,[(-13,-34,96.2),(-6,-34+hand*3.1,96.2),
                  (15,-34+hand*3.1,96.2),(22,-34,96.2)],
               (0,0,1), 5.71, 1.81, fabric=WOOD)
    _turn(m,(-11,-34,96.7),(21,-34,96.7),[(0,.86),(1,.86)],IRON)
    _turn(m,(-4,-34,96.7),(14,-34,96.7),[(0,1.4),(.14,2.35),(.92,2.27),(1,1.44)],LINEN)
    m.hulls += [((hand*65,0,0),(12,122,55)) for hand in SIDES]
    m.hulls += [((0,0,55),(139,108,84)), ((0,4,139),(138,49,71)),
                ((0,-47,71),(128,19,19))]


def _shears(m, x, y, z):
    """Overlapping tapered blades with a headed pin and bent finger loops."""
    for hand in SIDES:
        h = z+.79*(hand+1)/2
        m.cord([(x,y,h+.35), (x+1.8*hand,y+7,h+.35),
                (x+3.8*hand,y+10,h+.35)], 1.09, IRON)
        m.hoop((x+hand*5.1, y+14.6, h+.35), (3.97,5.45), 1.05, BRASS)
        outline = [(-.5,1.9),(-.89,-5.2),(.45,-18.2),(.89,-18.2),
                   (2.05,-8.3),(1.73,-1),(.89,1.9)]
        if hand < 0:
            outline.reverse()
        m.loft([[(x+hand*a,y+b,t) for a,b in outline] for t in (h,h+.83)],IRON)
    m.spin((x,y,z-.42), (3.4,3.4,2.83), DISK, BRASS, 16)
    m.block((x,y,z+2.02), (.51,2.76,.55), IRON)


def cutting_board(m):
    """Sash on an indigo bolt. Shears, brass rule and a silk pin cushion."""
    from build_shuangjin_details import fold

    m.block((0,0,0), (104,66,3.1), WOOD, .89)
    m.block((0,0,3), (100,62,1.37), THONG)
    for i, (x,y,cloth) in enumerate(((-18,0,LINEN),(-19,2,DYED),(-18,1,BLUE))):
        fold(m,(x,y,4.04+i*3.2),(56,49,4.14),cloth,4+i)
    # A narrow ivory facing folds back over the cut edge.
    _strap(m, [(-45.9,2,7.4),(-45.73,2,12.25),(-44,2,13.95),(-40,2,14.21),
               (-15,2,14.2),(7,2,14.11),(9.76,2,12.26),(9.76,2,7.6)],
           (0,1,0), 10.8, 1.23, fabric=LINEN)
    for hand in SIDES:
        _strap(m,[(-45,2+hand*3.72,13.91),(-41,2+hand*3.72,14.58),
                  (6,2+hand*3.72,14.56),(9.46,2+hand*3.72,12.96)],
               (0,1,0), .86, .87, fabric=THONG)
    # Place pins along the uncut edge rather than through the pattern.
    for i in range(5):
        x = -39+i*9.4
        _turn(m,(x,2,13.9),(x+1.6,2.6,16.4),[(0,.135),(1,.145)], IRON, 6)
        m.spin((x+1.6,2.6,16.1), (1.34,1.34,1.27), DISK, BRASS, 10)
    m.block((15,0,4.21), (4.38,54,1.6), BRASS)
    for i in range(25):
        m.block((14.07 if i%5 else 14.68,2*i-24,5.64),
                (1.83 if i%5 else 3.1,.29,.38), IRON)
    _shears(m, 34, -10, 4.78)
    # Cushion on its own wooden shoe, behind the handles.
    m.block((34,21,4.29), (23,14,2.5))
    m.spin((34,21,6.41), (22,14,10.6),
           [(.62,0),(.91,.13),(1,.37),(.96,.66),(.72,.87),(.35,.99),(.1,1)],BLUE,16)
    m.hoop((34,21,10.89), (10.75,6.88), .45, LINEN)
    for j in range(7):
        a = tau*j/7
        bx, by = 34+4.7*cos(a),21+3*sin(a)
        ex, ey, h = bx+4.2*cos(a), by+2.3*sin(a),24.56+sin(7.9*j)*.65
        _turn(m,(bx,by,13.3),(ex,ey,h),[(0,.154),(1,.148)], IRON, 6)
        m.spin((ex,ey,h-.47), (1.74,1.74,1.67),
               [(.49,0),(.98,.43),(.89,.78),(.44,1)], (BRASS,CLAY,JADE)[j%3], 10)
    m.hulls += [((0,0,0),(104,66,4.3)), ((-18,0,4.3),(54,46,9.77)),
                ((34,21,4.3),(22,13,12))]


BUILDERS = {
    "SM_Int_Furniture_57": grain_stand,
    "SM_Int_Decor_54": steelyard,
    "SM_Int_Furniture_58": porcelain_rack,
    "SM_Int_Decor_55": potters_bench,
    "SM_Int_Furniture_59": treadle_loom,
    "SM_Int_Decor_56": cutting_board,
}
