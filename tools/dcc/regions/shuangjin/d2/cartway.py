"""The customs-lane teashop. Local dimensions in cm.

The shade bears on the *face* of the fascia, clear of the travelling
shutter and the lantern. The mark hangs off the street end of the rail
beside the soaking tub. The bundled strips, apron and seal are part of
the same trade as the dry shop work in canework.py.
"""
from math import cos, pi, sin, sqrt, tau

from build_shuangjin_doors_props import (
    BRASS, CORD, IRON, PLANK, SIDES, WOOD, cell,
)

# Crop single fibres and straight grain. Only the printed seals use a full cell.
REED = (1, (.516, .646, .735, .728))
HONEY = (1, (.536, .54, .642, .599))
PALE = (1, (.018, .842, .228, .912))
INDIGO = (2, (.036, .035, .206, .15))
WRAP = (1, (.271, .778, .471, .862))
CLOTH = (2, (.508, .02, .992, .47))


def _ring(m, mat, xyz, radius, width, depth, *, upright=False, cuts=48):
    """Annulus with real front, return and inside faces."""
    x, y, z = xyz
    w, d = width*.5, depth*.5
    section = ((w,-d), (w,d), (-w,d), (-w,-d))
    rings = []
    for i in range(cuts):
        a = tau*i/cuts
        def point(r, t):
            u, v = (radius+r)*cos(a), (radius+r)*sin(a)
            return (x+u, y-t, z+v) if upright else (x+u, y+v, z+t)
        rings.append(m.points(point(r,t) for r,t in section))
    for a,b in zip(rings, rings[1:]+rings[:1]):
        for k in range(4):
            m.face(mat, [a[k-1], b[k-1], b[k], a[k]])


def _mark(m):
    """A split-cane hoop, a ring of crossed splints and a tea paper on each face."""
    x, y, z = -247, -421, 221
    for side in SIDES:
        p = x+side*17
        m.line(CORD, [(p, y, z+28), (p+side*1.5,-418,268), (p+side*9,-424,310)], 1.3)
        m.line(BRASS, [(p,y,z+26), (p,y,z+34)], 1.75, 10)
        # Wrapped eye under the rail.
        for j in range(3):
            u = p+side*9+(j-1)*1.65
            m.line(CORD, [(u,-425+4.5*cos(a*pi/7),312+4.5*sin(a*pi/7))
                          for a in range(14)], .94, 6)
    hub = (x, y, z)
    for radius, width, depth, mat in ((33, 2.7, 5.4, REED), (34.6, 1.4, 3.4, HONEY),
                                      (23.8, 2.9, 4.9, WOOD), (25, 1.45, 5.5, BRASS)):
        _ring(m, mat, hub, radius, width, depth, upright=True, cuts=56)
    for i in range(32):
        a = tau*i/32
        def pos(r, angle, offset):
            return x+r*cos(angle), y+offset, z+r*sin(angle)
        for side in SIDES:
            # Reverse the crossings on the back. The retaining hoop hides the ends.
            m.line(REED if side>0 else HONEY, [pos(24.6,a,-side*.95),
                   pos(29,a+side*.087,-side*.66),pos(32.9,a+side*.16,-side*.75)], .81, 6)
        if i%4 == 0:
            for t in (-.036,0,.036):
                m.line(WRAP, [pos(31,a+t,1.2),pos(31.7,a+t,3.1),pos(35.7,a+t,2.8),
                              pos(35.7,a+t,-2.8),pos(31.7,a+t,-3.1),pos(31,a+t,-1.2)], .72, 6)
    first = len(m.faces)
    m.loft(PLANK, [[(x+23.5*cos(tau*j/48),y+dy,z+23.5*sin(tau*j/48))
                    for j in range(48)] for dy in (1.56, -1.56)])
    glyph = cell(0, 3)  # 茶
    for i, side in enumerate(SIDES, first):
        m.mats[i] = glyph
        m.uvs[i] = [(.125-side*(m.vertices[p].x-x)*.00492,.875+(m.vertices[p].z-z)*.00492)
                    for p in m.faces[i]]
    # A tied end breaks the circular silhouette at the bottom.
    m.line(CORD, [(x-3,y,z-32), (x-2,y,181), (x+2,y,177), (x+4,y,182), (x+3,y,z-32)], 1.15)
    for i in range(7):
        u = i-3
        m.line(WRAP, [(x+.33*u,y,181), (x+.48*u,y-.1*u,174),
                      (x+.95*u,y+.4*sin(i),166+i%3)], (.74,.63,.53), 6)
    m.turn(BRASS,(x,y),[(176,2.65),(178,2.65),(180,3.6),(181,2.75)],12)
    m.block((x,y,z),(65,6,65))


def _cloth(m):
    """Joined linen and indigo panels with a rolled lip and a loose edge."""
    # s runs from the wall to the rail. a follows the arc around the rail.
    # t measures the hanging margin. Both faces share a single perimeter.
    profile = [(j/14,0,0) for j in range(15)]
    profile.extend((1,j*pi/12,0) for j in range(1,7))
    profile.extend((1,pi/2,j/6) for j in range(1,7))
    spans = ((-280,-125,30,CLOTH),(-125,125,42,INDIGO),(125,280,30,CLOTH))
    stations = []
    for i,(lo,hi,cuts,mat) in enumerate(spans):
        for k in range(cuts+(i==2)):
            u = k/cuts
            x = lo+(hi-lo)*u
            e = sin(pi*u)
            # Place a station over each timber spar to gather the two adjacent bays.
            mid = .4 if i==0 else .6
            bay = e if i==1 else sin(pi*(u/mid if u<=mid else (u-mid)/(1-mid)))
            hollow = bay*((7.8 if i==1 else 3.4)+1.3*sin(7*pi*u+i))
            gather = e*(2.1*sin(6*pi*u+i)+.7*sin(14*pi*u))
            drop = 15 + (2*(1-u), -2*e, 4*u)[i]
            hem = drop+e*(2.8*sin(pi*u+i)+1.1*sin(5*pi*u+i))
            stations.append((x,hollow,gather,hem,bay,e))
    count = len(stations)-1
    start, first = len(m.faces), len(m.vertices)

    def surface(u, j, side):
        s,a,t = profile[j]
        x,hollow,gather,hem,_,_ = stations[round(u*count)]
        z = 339.15-21.15*s-hollow*sin(pi*s)
        y = -343-82*s
        r = 6+side*.16
        return x, y-r*sin(a)-t*t*gather, z-6+r*cos(a)-hem*t

    lengths = [82*s+6*a+15*t for s,a,t in profile]
    along = [v/lengths[-1] for v in lengths]
    m.shell(CLOTH, count, along, surface)
    # UVs may split at the two sewn seams. The vertices and motion never do.
    offset = 0
    step = count*(len(profile)-1)
    for _,_,cuts,mat in spans:
        left,top,right,bottom = mat[1]
        for side in range(2):
            for j in range(len(profile)-1):
                for k in range(cuts):
                    f = start+side*step+j*count+offset+k
                    uv = []
                    for p in m.faces[f]:
                        row,col = divmod(p-first,count+1)
                        x,y = (col-offset)/cuts,along[row%len(profile)]
                        uv.append((left+(right-left)*y, 1-top-(bottom-top)*x))
                    m.uvs[f] = uv
                    m.mats[f] = mat
        offset += cuts
    for i in range(first,len(m.vertices)):
        j,k = divmod(i-first,count+1)
        s,_,t = profile[j % len(profile)]
        *_,bay,e = stations[k]
        m.weights[i] = .29*(sin(pi*s)*bay)**2 + t**1.6*(.52+.43*e*e)

def shade(m):
    """Bolted fascia cleats and a cotton shade above the full 240 cm opening."""
    # These coordinates are measured from the floor centre of the existing kit.
    # Local -Y faces the street. Keep the rail behind the cartway edge.
    m.box(WOOD, (0,-337,334), (568,9,10))
    m.box(WOOD, (0,-342.55,337.5),(562,3.2,3.7),.32)
    m.box(PLANK, (0,-425,312), (572,7,7), .94)
    for x in (-259,-212,0,212,259):
        # The return fits above the 3 cm moulding, clear of the rolled shutter.
        m.box(WOOD, (x,-333,342), (19.5,16,4), .5)
        for dx in (-5.4,5.4):
            m.line(BRASS, [(x+dx,-339,336),(x+dx,-342,341)], 1.45,10)
    m.block((0,-381,324),(563,95,28))
    for side in SIDES:
        x = side*218
        m.line(WOOD, [(x,-337,332),(x,-424,309)], 4.1, 12)
        m.line(WOOD, [(x,-337,328),(x,-338,269)], 4.5, 12)
        m.line(WOOD, [(x,-339,275),(x,-359,290),(x,-403,314)], (4,3.8,3.5), 10)
        # Two post saddles transfer the weight of the projecting sign rail.
        for z in (275,302):
            m.box(WOOD, (x,-330.68,z),(9,15,7.2), .74)
            m.line(IRON, [(x,-341,z),(x,-333,z)], 2.6, 10)
            m.line(BRASS, [(x,-344,z),(x,-338,z)], 1.93,10)
        m.block((x,-356,295),(9,57,47))
        for i in range(3):
            u = 279.5-i*2.5
            m.box(CORD, (side*u,-425,312), (2.6,7.7,7.7),.68)
        m.box(BRASS, (side*283.5,-425,312),(4,7.9,7.9),.5)
    for x in (-278,-125,125,278):
        m.line(REED, [(x,-334,336.5),(x,-425,314.8)], 2.15,12)
        for y,z in ((-417,316.4),(-404,319.5),(-360,330.4),(-342,334.6)):
            m.line(HONEY, [(x,y+1,z+.28),(x,y-1,z-.28)],2.42,10)
        m.line(CORD, [(x,-429,309),(x,-425,316.55),(x,-422,311)], 1.15)
    _cloth(m)
    _mark(m)


def _staves(m):
    # A low chine and bottom board, visible below the taper of the staves.
    m.turn(WOOD, (0,0), [(0,21.6),(.65,22.25),(3.8,22.4),(5.25,21.9)],32)
    for i in range(20):
        a = i*pi/10
        top = 53+.62*sin(7*a)+.22*cos(3*a)
        def board(z, r, bevel):
            angle = .156-bevel*.022
            return [(radius*cos(a+theta),radius*sin(a+theta),z)
                    for radius,step in ((r-bevel,1),(r-2.5+bevel,-1))
                    for theta in (-angle*step,0,angle*step)]
        m.loft(WOOD if i%7 else PALE,
               [board(2.6,22.4,.24),board(5,22.8,0),board(21,24.8,0),
                board(44,26.6,0),board(top-.56,26.9,0),board(top,26.9,.5)])
    for i,(r,z) in enumerate(((23.87,9.6),(26.83,39.6),(27.26,48.5))):
        _ring(m, IRON if i!=1 else WRAP,(0,0,z),r,1.35,2.8,cuts=60)
        for k in range(10):
            a = (k*2+(1 if i==1 else 0))*pi/10
            def nail(rad):
                return rad*cos(a),rad*sin(a),z
            m.line(BRASS,[nail(r-.1),nail(r+1.04)],.71,8)
    for side in SIDES:
        m.box(WOOD,(side*25,0,54),(4.7,8.2,10.7),.87)
        m.line(CORD, [(side*25,-2,54),(side*26,-2.8,62),(side*24.7,0,65),
                      (side*26,2.8,62),(side*25,2,54)], 1.34,9)
    # A dark still surface, its raised meniscus and a few wet rings around the splints.
    m.turn(IRON,(0,0),[(35,23.6),(40.5,24.26),(40.83,24.33),(40.5,23.24),(40.52,22.12)],60)
    for x,y,r in ((-12,6,5.5),(-12,6,7.6),(14,3,5.1),(14,3,6.6),(14,3,8.35)):
        _ring(m, IRON,(x,y,40.58),r,.35,.16,cuts=28)
    # A rinsed coil floating around the sides below the oak cross stick.
    for i in range(4):
        _ring(m, REED if i%2 else HONEY,(0,0,40.74+i*.95),22.9-i*.3,1.4,1.12)


def _bent_strip(m, y, r, top, mat):
    # A split lath drawn into a long arch around a wet bending former.
    rings = []
    for j in range(29):
        a = pi*j/28
        p,q = top*cos(a),-r*sin(a)
        h = sqrt(p*p+q*q)
        x,z = -r*cos(a),39+top*sin(a)
        rings.append([(x+s*p*.55/h,y+t*1.39,z+s*q*.55/h)
                      for s,t in ((-1,-1),(1,-1),(1,1),(-1,1))])
    m.loft(mat,rings)


def _fan(m, x, y, side):
    # Split ends splay above two staggered, cord-bound bundles. The darker
    # ends disappear into the water. Each slat has a pared, unpainted tip.
    for i in range(13):
        row = i//5
        offset = i%5-2
        a = .38*sin(i+side*1.81)
        dx,dy = cos(a),sin(a)
        length = (76 if side>0 else 57)+9*sin(11*i+.42)+5*sin(3*i)
        rings = []
        for u in (0,.15,.27,.43,.59,.74,.89,.986,1):
            bend = max(u-.26,0)**1.64
            cx = x+offset*2.4 + bend*(side*(7+sin(i*2)*3)+offset*5.9)
            cy = y+(row-1)*1.5 + bend*((row-1)*12+4*cos(i*1.9))
            z = 38+length*u
            w,t = (.8,.18) if u==1 else (1.06,.38)
            rings.append([(cx+dx*s-dy*v,cy+dy*s+dx*v,z) for s,v in ((-w,-t),(w,-t),(w,t),(-w,t))])
        m.loft(REED if i%4 else HONEY,rings)
    for z,mat in ((55.2,WRAP),(56.8,CORD),(58.4,WRAP)):
        m.line(mat,[(x+6.48*cos(i*tau/20),y+2.96*sin(i*tau/20),z+.14*sin(.6*i))
                    for i in range(21)],.89,7)
    m.line(CORD,[(x+1,y-2.5,57),(x-2,y-3.6,58),(x-1.2,y-3.4,56),
                 (x+.8,y-4.4,56.4),(x+2,y-5.3,51),(x+4,y-6.3,49)],.77,7)


def soaking_tub(m):
    """A stave tub at the corner. Keep the flared rim clear of both posts."""
    _staves(m)
    _fan(m,-10.5,7,-1)
    _fan(m,10,10,1)
    for y,r,h,mat in ((-4,17,49,REED),(-7.6,16,44,HONEY),(-11,15,39,REED)):
        _bent_strip(m,y,r,h,mat)
    # Tapered hardwood stick across the rim pins a fresh length of cane.
    m.box(WOOD,(0,1,54.8),(55.9,3.8,4.4),.67)
    m.box(HONEY,(0,1.4,57.45),(50,2.5,1.25),.21)
    for x in (-21,21):
        for j in (-1,0,1):
            m.box(WRAP,(x+1.36*j,1,55.37),(1.44,4.58,6.5),.37)
    m.block((0,0,26.8),(46,41,53.6))
    m.block((0,0,26.8),(35,50,53.6))
    m.block((0,4,83),(41,26,63))
