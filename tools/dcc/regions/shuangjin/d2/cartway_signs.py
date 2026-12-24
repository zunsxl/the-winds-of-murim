"""Three fascia-mounted trade signs on the North Border Cartway.

In centimetres. Suspension is the top back edge of the fixing, not
the centre of the board. A sign faces -Y in its building's local frame.
"""
from math import cos, pi, sin, tau

from build_shuangjin_doors_props import (
    BRASS, CORD, IRON, LINEN, PLANK, SIDES, WOOD, cell,
)
from regions.shuangjin.d2.cartway import (
    CLOTH, HONEY, INDIGO, REED, _ring,
)


def _round(m, mat, x, y, z, radius, depth, *, corners=48, mark=None):
    """Turn the grain across the rim. Read both faces from the street."""
    first = len(m.faces)
    m.loft(mat, [[(x+radius*cos(tau*(i+.5)/corners), y+dy,
                   z+radius*sin(tau*(i+.5)/corners)) for i in range(corners)]
                 for dy in (depth/2, -depth/2)])
    if mark is None:
        return
    row,col = divmod(mark,4)
    for i, hand in enumerate(SIDES, first):
        m.mats[i] = cell(mark,3)
        m.uvs[i] = [(.125+.25*col-hand*(m.vertices[p].x-x)*.115/radius,
                     .875-.25*row+(m.vertices[p].z-z)*.115/radius)
                    for p in m.faces[i]]


def _bracket(m, x, end):
    """Hang a rail below the fascia, clear of the carved key and its bevel."""
    m.box(WOOD, (x,-6,-2.4), (16,12,4.8), .46)
    m.box(WOOD, (x,(end-5)/2,-5.8), (10,-end-5,10.5), .73)
    m.box(IRON, (x,end+3,-6), (10.8,2.8,11.5), .34)
    for hand in SIDES:
        m.line(BRASS, [(x+hand*5.86,-10,-2.13), (x+hand*5.86,-13.1,-2.13)], 1.17, 10)
    m.line(WOOD, [(x,-7,-6), (x,-10,-16.7), (x,-17,-17.4), (x,end+4,-7.7)], 2.72)
    m.line(IRON, [(x,-13,-13.6), (x,-10,-19.4)], 1.82)


def _binding(m, x, y, z, r, turns=3):
    for j in range(turns):
        u = x+(j-(turns-1)/2)*1.83
        m.line(CORD, [(u, y+r*cos(tau*i/18), z+r*sin(tau*i/18))
                      for i in range(18)], .99, 6)


def _rice_panicle(m, x, y, z, lean):
    """A bent stalk with paired gilt grains and the long blade at the base."""
    def p(t, a=0, b=0):
        return x+lean*(4*t*t+2*t)+a, y+b, z+29*t
    m.line(HONEY, [p(i/7) for i in range(8)], 1.02)
    for i in range(6):
        t = .23+i*.129
        for hand in SIDES:
            m.line(BRASS, [p(t),p(t+.08,3.1*hand,-.56),p(t+.18,4.3*hand,-1.1)],
                   (.71,1.58,.36))
    for hand in SIDES:
        m.line(REED, [p(0),p(.23,4.2*hand,-.6),p(.52,8.4*hand,-.46)],
               (.82,1.76,.21))


def rice(m):
    """米 and a sheaf under the grain dealer's cornice."""
    # The cornice stays high and clear. Only the two outer boards
    # hang below the header. The grain bin is on the side of the seal.
    for x in (-190,-87,87,190):
        _bracket(m, x, -54)
    m.box(WOOD, (0,-51,-10.25), (448,11.5,11.5), .92)
    m.box(PLANK, (0,-57,-8), (436,2.4,4.1), .44)
    m.box(BRASS, (0,-57.2,-13.5), (438,2.7,1.1), .21)
    m.block((0,-50,-10.25), (445,12,11.5))
    for j in range(-6,7):
        x = 21.6*j
        for hand in SIDES:
            m.line(HONEY, [(x,-58,-7.41), (x+6.8*hand,-59,-11.41),
                           (x+10.8*hand,-58,-9)], .83, 6)
    for side in SIDES:
        x = side*174
        mark = 2 if side<0 else None
        m.box(BRASS, (side*220,-51,-10.25), (4.4,12.4,12.4), .62)
        for hand in SIDES:
            u = x+hand*19
            _binding(m,u,-51,-10.25,6.57)
            m.line(IRON, [(u,-51,-15),(u,-53,-25),(x+hand*15,-53,-36.4)], 1.27)
            m.line(BRASS, [(u,-52,-19),(u,-53,-24)], 1.82)
        z = -63
        hub = (x,-53,z)
        _round(m, WOOD, *hub, 33.8, 7, corners=12 if side>0 else 48)
        _ring(m, BRASS, hub, 33.8, 2.4, 8.2, upright=True)
        _ring(m, REED, hub, 29.71, 5.86, 8.1, upright=True)
        _round(m, INDIGO, *hub, 27.8, 9.3, mark=mark)
        for j in range(12):
            a = tau*(j+.5)/12
            u,v = x+31*cos(a),z+31*sin(a)
            m.line(BRASS, [(u,-56.88,v),(u,-58.5,v)], 1.13, 10)
        if side>0:
            for j in (-1,0,1):
                _rice_panicle(m, x+j*6.68, -58, z-15.3-.97*abs(j), j)
            for j in range(3):
                m.line(CORD, [(x-10,-58.61,z-12-2*j), (x,-59.4,z-12-2*j),
                              (x+10,-58.61,z-12-2*j)], 1.05)
        m.block(hub, (61,8.4,61))
        m.turn(WOOD, (x,-53), [(-114,2),(-112,4.7),(-105,4.4),(-102,2.3),(-96,2.17)], 12)
        m.turn(BRASS, (x,-53), [(-117,1.65),(-115,3),(-113,2.84)], 12)
        for j in range(3):
            h = -107.3+j*2.03
            m.turn(HONEY, (x,-53), [(h,4.5-j*.34),(h+1.5,4.49-j*.34)], 12)
    # The hood is the rain break. Its far nose is the front of the sign.
    m.box(WOOD, (0,-57,-2), (436,26,4), .69)
    for j in range(-9,10):
        m.line(IRON, [(j*23,-62,-4), (j*23,-62,-.17)], 1.38)



def _flask(m, hand, z):
    """Low relief in a dark field. A small gilded seal sits on the belly."""
    first = len(m.vertices)
    y = hand*4.7
    profile = [(-27,10.6),(-24,10.6),(-21,13.4),(-17,17.2),(-11,19.4),
               (-4,19.8),(2,18.8),(6,16.7),(10,12.1),(14,7.3),
               (17,6.1),(25,5.4),(28,8.3),(31,8.3),(31.6,6.9)]
    m.turn(LINEN,(0,0),[(z+h,r) for h,r in profile],32)
    for p in m.vertices[first:]:
        p.y = y+p.y*.286
    for h,w in ((-25,11), (12,10), (24,6), (29,8)):
        m.line(BRASS, [(-w,y,z+h),(0,y+hand*(.35+w*.28),z+h),(w,y,z+h)],1.01)
    _round(m,WOOD,0,hand*9.34,z-6.4,9.7,2.9,corners=16,mark=15)
    # A pair of gold staple stitches run over the shoulder. Their
    # position answers the small mended bowl below the shop stair.
    m.line(IRON, [(4.4,y+hand*1.34,z+19),(3.3,y+hand*2.1,z+14),
                  (8.9,y+hand*3.3,z+7),(13.9,y+hand*3.7,z+5),
                  (13.6,y+hand*4.32,z-4.5)], .57)
    for x,dy,h in ((7.8,3.74,8.2),(13.85,4.3,1.62)):
        m.line(BRASS, [(x-3,y+hand*(dy-.87),z+h),(x-.2,y+hand*dy,z+h+.72),
                       (x+2.84,y+hand*(dy-.78),z+h+1.37)], .78)


def ceramics(m):
    """A double-faced porcelain roundel angled down the cartway."""
    # The fixing sits in the uncarved rebate between the key and one
    # gallery tile. Keep the top at z = 333 cm, clear of the drip rail.
    m.box(WOOD,(0,-6,-3.02),(16,12,6.04),.41)
    m.box(WOOD,(0,-52,-5.6),(10,92,10.5),.78)
    m.box(BRASS,(0,-94,-5.6),(10.94,3.1,11),.67)
    m.line(WOOD,[(0,-8,-6),(0,-19,-18),(0,-31,-18),(0,-49,-9)],3.15)
    for hand in SIDES:
        m.line(BRASS, [(hand*5.67,-8,-2.88),(hand*5.67,-13.2,-2.88)],1.37,10)
    m.block((0,-53,-5.34),(10,89,9.5))

    # Build the ornament face-on, then turn the entire hanging assembly
    # through 35 degrees. The two broad faces have independent relief.
    origin = len(m.vertices)
    angle = 35*pi/180
    c,s = cos(angle),sin(angle)
    z = -79.5
    m.line(WOOD, [(-63,0,-9.3),(63,0,-9.3)], 4.63, 12)
    for hand in SIDES:
        m.line(BRASS, [(hand*59,0,-9.3),(hand*64.8,0,-9.3)],
               (5.1,4.87), 12)
        _binding(m, hand*21,0,-9.3,4.57)
        m.line(IRON, [(hand*21,0,-12),(hand*21,0,-25),(hand*24,0,-37)], 1.52, 10)
        m.turn(BRASS,(hand*21,0),[(-26,1.89),(-23,2.86),(-21,2.86),(-18,1.91)], 12)
        m.line(WOOD, [(hand*6,0,-7.22),(hand*24,0,-17.8),
                      (hand*41,0,-12)], 2.33, 8)
    hub = (0,0,z)
    _round(m, INDIGO, *hub, 39.68, 9.54, corners=64)
    for r,width,depth,mat in ((40,4.7,10.53,WOOD),(38.16,1.67,10.92,BRASS),
                              (47.29,4.91,10.1,PLANK),(49.7,1.43,10.54,BRASS)):
        _ring(m,mat,hub,r,width,depth,upright=True,cuts=56)
    for j in range(28):
        arc = tau*j/28
        def point(r,a,h=0):
            return r*cos(arc+a),h,z+r*sin(arc+a)
        m.line(REED, [point(41,-.027),point(44.6,.085),point(47.64,.134)], 1.49, 6)
        if j%2:
            m.line(BRASS, [point(47,.065,-5.71),point(47,.065,5.71)], 1.47, 10)
    for hand in SIDES:
        _flask(m,hand,z)
        for side in SIDES:
            # Two fired half-moons bracket the neck of the flask.
            m.line(HONEY, [(side*(25+5*cos(a*pi/16)),hand*5.28,z+18.7*sin(a*pi/16))
                           for a in range(-8,9)], .92)
            _round(m,BRASS,side*25,hand*5.55,z,2.41,1.8,corners=10)
    m.turn(WOOD,(0,0),[(-142,1.53),(-140,3.6),(-135,5),(-132,2.8),(-128,2.5)],16)
    m.turn(BRASS,(0,0),[(-139.5,4.4),(-137,4.87),(-135,5.48)],16)
    for p in m.vertices[origin:]:
        p.x,p.y = c*p.x-s*p.y, -56+s*p.x+c*p.y
    for i in range(-2,3):
        u = i*18
        m.block((c*u,-56+s*u,z), (20,19,57 if abs(i)==2 else 80))



def _sample(m, x, width, drop, tone, trim, phase):
    """One cut end folded over the roller, with integral edge binding."""
    # Fit the return around the batten first. Hold each cloth vertex at
    # the rail, then gradually free the lower edge to the wind.
    stations = [(pi*(i/10-.5),0) for i in range(11)]
    stations.extend((pi/2,j/22) for j in range(1,23))
    cols = 18
    first, start = len(m.vertices), len(m.faces)

    def surface(u, i, hand):
        a, t = stations[i]
        r = 4.68 + hand*.35
        wave = 1.36*sin(4*pi*u+phase+.51*t)+.57*sin(8*pi*u+1.4*phase)
        billow = sin(t*1.72)*2.5
        hem = 1.19*sin(tau*u+phase)+.74*cos(5*pi*u+phase)
        return (x+width*(u-.5)+.53*t*t*sin(3.4*t+phase),
                -27-r*sin(a)-billow+wave*t,
                -11+r*cos(a)-t*(drop-11-hem))

    rows = len(stations)
    arc = [(4.68*(a+pi/2)+(drop-11)*t)/(4.68*pi+drop-11) for a,t in stations]
    m.shell(tone, cols, arc, surface)
    for side in range(2):
        for i in range(rows-1):
            for j in range(cols):
                f = start+(side*(rows-1)+i)*cols+j
                # The edge thread and both bands move with their swatch.
                binding = j in (1,cols-2) or i in (rows-3,rows-5)
                mat = trim if binding else tone
                l,top,r,b = mat[1]
                uv = []
                for p in m.faces[f]:
                    q,c = divmod(p-first,cols+1)
                    t = arc[q % rows]
                    uv.append((l+(r-l)*t,1-top-(b-top)*c/cols))
                m.mats[f],m.uvs[f] = mat,uv
    for p in range(first,len(m.vertices)):
        q,c = divmod(p-first,cols+1)
        _,t = stations[q % rows]
        m.weights[p] = t**1.67*(.83+.11*cos(tau*c/cols))


def tailor(m):
    """A framed cloth seal and three dye lots over the cutting room."""
    # The projecting lower pins must clear the inside of the cartway.
    # On the skewed front even the west corner stays behind the kerb.
    for x in (-192,-117,0,117):
        _bracket(m,x,-27)
    m.line(WOOD, [(-210,-27,-11),(210,-27,-11)],4.49,18)
    m.block((0,-27,-11), (417,9,9))
    m.box(WOOD, (0,-15.5,-2.86), (385,19,4.5))
    m.box(PLANK, (0,-24,-3.4), (397,4.5,4.14),.72)
    for hand in SIDES:
        x = 205*hand
        m.line(BRASS, [(x-3.12,-27,-11),(x+3.12,-27,-11)], (5.39,5.63), 16)
        for j in range(2):
            u = (110-j*6)*hand
            m.line(HONEY, [(u-1.84,-27,-11),(u+1.84,-27,-11)],5.11)
    # Lozenge stretcher with a pierced corner at each suspension.
    x = -166
    for hand in SIDES:
        u = x+hand*23
        _binding(m,u,-27,-11,4.75)
        m.line(CORD, [(u,-27,-12),(u,-28,-24),(u,-28,-32)], 1.55)
        m.line(BRASS, [(u,-28,-20),(u,-28,-26)], 2.46)
    m.box(WOOD, (x,-28,-61), (69.3,6.4,69), .8)
    m.box(INDIGO, (x,-28,-61), (65,8.23,65))
    _round(m, WOOD, x,-28,-61,30.75,10.35,corners=8,mark=3)
    _ring(m,BRASS,(x,-28,-61),30.7,1.9,11.46,upright=True,cuts=8)
    m.block((x,-28,-61), (69,9,68))
    for hand in SIDES:
        for side in SIDES:
            u,z = x+hand*27,-61+side*26
            m.line(BRASS, [(u,-35.5,z),(u,-21,z)], 1.99, 10)
            m.line(REED, [(u,-35,z-4), (u-4*hand,-38,z), (u,-35,z+4)], 1.12)
        u = x+hand*28
        m.turn(BRASS,(u,-28),[(-109,1.5),(-106,3.1),(-102,3.4),(-98,1.58),(-94.78,1.84)],12)
        m.line(PLANK, [(u,-38,-32), (u,-38,-90)], 1.92, 10)
        for h in (-32,-90):
            m.line(BRASS, [(u,-41,h),(u,-30,h)], 1.69, 10)
    # The three ends hang at different lengths so the cut remains
    # legible across the lane and clears the open double leaf.
    _sample(m,140,23.6,89.4,INDIGO,LINEN,0)
    _sample(m,166,22.7,104,CLOTH,INDIGO,1.3)
    _sample(m,191,21.3,96.5,INDIGO,CLOTH,2.3)


BUILDERS = {
    "SM_Trade_Sign_44": rice,
    "SM_Trade_Sign_45": ceramics,
    "SM_Trade_Sign_46": tailor,
}
