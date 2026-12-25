"""New-build junk and shipwright's gear at the second freight pier.

Author the eight pieces in one yard frame, centimetres above the caulking bed.
The forward end of the keel is +X. The caulked flank faces the water (+Y).
The catalog bottom-centres the solids. stock_sites holds their offsets.
"""
from math import cos, pi, sin, tau

from mathutils import Vector

from build_shuangjin_doors_props import (
    BRASS, IRON, LINEN, SIDES, WOOD, cell,
)
from .quay_freight import FRESH_CUT, _timber

RED = cell(8,3)
PLANKS = FRESH_CUT  # follow each cut on the common TradeClamp board
BLUE = (2, (.055,.046,.194,.178))
CEDAR = (3, (.902,.177,.982,.235))  # clear stock below the scarf joint


def _run(m, mat, rings, seed):
    """Follow the grain around the bilge and along the full strake.

    In a wrap, give each face the actual length of its two edges. In a
    clamped board sample, turn at the saw cuts and never cross the seams.
    """
    rows = [[Vector(p) for p in ring] for ring in rings]
    first = len(m.faces)
    m.loft(mat, rows)
    n = len(rows[0])
    along = [.391*seed]*n
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        for j in range(n):
            span = ((b[j]-a[j]).length+(b[j-1]-a[j-1]).length)/2
            breadth = ((a[j]-a[j-1]).length+(b[j]-b[j-1]).length)/2
            if mat[1]:
                u0, v0, u1, v1 = mat[1]
                mid = 1-(v0+v1)/2
                r = min((v1-v0)*.494, breadth*.0015)
                width = min((u1-u0)*.99, span*.003)
                u = u0+(u1-u0-width)*((seed*.53+j*.65+i*.129) % 1)
                uv = [(u, mid-r), (u, mid+r), (u+width, mid+r), (u+width, mid-r)]
            else:
                s = .0041
                u, v = .731*seed+.41*j, along[j]
                w, h = breadth*s, span*s
                uv = [(u,v), (u+w,v), (u+w,v+h), (u,v+h)]
                along[j] += h
            m.uvs[first+2+i*n+j] = uv


def mould(s, v, skin=0):
    """A wide cargo hold, squared stern and a shallow V under the prow.

    s is the station along the keel (-1 at the transom), v the signed
    station across one frame. At skin zero the planks meet the futtocks.
    Rake the stem out over the water and carry the upper sheer well aft.
    """
    bow = max(0, s)
    keel = 115+62*s**4+118*bow**5
    rail = 386+68*s*s+91*s**4+66*bow**5
    half = 258-73*s*s-58*s**4-92*bow**3
    theta = 1.38*v
    return Vector((854*s+(76*s+36*bow**3)*v*v,
                   half*sin(theta)/sin(1.38)+skin*sin(theta),
                   keel+(rail-keel)*(1-cos(theta))/(1-cos(1.38))-skin*cos(theta)))


def _rib(m, i):
    # Broad fresh floors, worn inner arrises, and a narrow land inside the
    # gunwale to catch the cabin knees. Leave the daylit side unplanked.
    flitch = [(-9,-18), (9,-18), (11,-16), (11,.6), (-11,.6), (-11,-16)]
    rows = [[mould(i/12+x/854, v/14, d) for x, d in flitch] for v in range(-14,15)]
    _run(m, PLANKS if i % 4 == 1 else CEDAR, rows, i)


def _plank(m, mat, low, high, start=-1, stop=1, inner=-.65, outer=8):
    trim = min(.0037, (high-low)*.17)
    corners = ((low,inner), (low,outer-1.02), (low+trim,outer),
               (high-trim,outer), (high,outer-1.02), (high,inner))
    # The ends of every plank land at the centre of a frame.
    count = round((stop-start)*12)
    rows = [[mould(start+i/12, v, t) for v,t in corners] for i in range(count+1)]
    _run(m, mat, rows, low*41)


def _bolt(m, s, v, d, mat=IRON, r=1.85):
    m.line(mat, (mould(s,v,d-3), mould(s,v,d+.58)), r, 7)


def _sides(m):
    for side in SIDES:
        # The two gangs are at different stages. On the inshore side the
        # lower strakes stop in a stair just beyond the trestle on the right.
        for j in range(15):
            a, b = sorted((side*(j+.009)/15, side*(j+.991)/15))
            mat = (WOOD, WOOD, WOOD, WOOD, PLANKS, PLANKS, PLANKS, WOOD,
                   PLANKS, PLANKS, PLANKS, RED, BLUE, BLUE, WOOD)[j]
            if j <= 4 or side > 0:
                ranges = ((-12, 12),)
            else:
                ranges = ((-12, (-3,-5,-7,-8)[min(j-5,3)]),
                          ((5,6,7,8,9)[min(j-5,4)], 12))
            for left, right in ranges:
                _plank(m, mat, a, b, left/12, right/12)
                for i in range(left, right+1):
                    if i not in (left,right) and (i+j) % 2:
                        continue
                    _bolt(m,i/12,(a+b)/2,8,BRASS if j > 10 else IRON)
        for lo, hi, d, mat in ((.397,.442,12,WOOD),(.711,.744,13,WOOD),
                               (.762,.774,10,BRASS),(.93,.941,10,BRASS)):
            a, b = sorted((side*lo,side*hi))
            for l, r in ([(0,24)] if side == 1 else [(0,4),(21,24)]):
                _plank(m,mat,a,b,l/12-1,r/12-1,6,d)
        # The last long piece stays off the rail by the uncaulked opening.
        a,b = sorted((side*.962,side*1.019))
        for u,w in ([(-12,12)] if side == 1 else [(-12,-6),(7,12)]):
            _plank(m,WOOD,a,b,u/12,w/12,-19.2,14)
            for i in range(u,w+1):
                _bolt(m,i/12,side*.988,14,BRASS,2.2)
        a,b = sorted((side*.665,side*.696))
        _plank(m,WOOD,a,b,inner=-26,outer=-15.8)
        for i in range(-11,12):
            _bolt(m, i/12, side*.68, -24.65, IRON)


def _ways(m):
    # Lengthwise keel baulks under seven transverse cribs. The angled
    # shores work in compression, wedged between dogs and heavy rib lands.
    for y in (-67, 67):
        m.box(WOOD, (0,y,11), (1470,32,22), 1.5)
        m.block((0,y,11), (1470,32,22))
    for i in range(-9,10,3):
        s = i/12
        x = 854*s
        m.box(WOOD, (x,0,35), (38,652,26), 1.65)
        m.block((x,0,35), (38,650,26))
        top = mould(s,0).z-36
        m.box(WOOD,(x,0,(48+top)/2),(36,88,top-48),1.3)
        m.block((x,0,(24+top)/2),(36,88,top-24))
        for side in SIDES:
            y = side*295
            m.box(WOOD,(x,y,15),(45,64,30),1.5)
            m.block((x,y,15),(44,63,30))
            m.box(IRON,(x,side*313,47),(40,11,14),1.1)
            for t, v, b in ((154,.325,24), (296,.634,19)):
                foot = (x,t*side,44)
                crown = mould(s,side*v,-3 if i not in (-9,9) and side < 0 else 3)
                _timber(m,foot,crown,b,b,across=(1,0,0),tip=.84)
                _timber(m,(x,t*side,47),(x,(t-54)*side,49),12,b+2,
                        across=(1,0,0),mat=CEDAR,tip=.24)
                # Two short axis-aligned boxes follow the leaning shore.
                for j in range(2):
                    a,b = (Vector(foot).lerp(crown,k/2) for k in (j,j+1))
                    m.block(tuple((a+b)/2), [abs(a[k]-b[k])+14 for k in range(3)])
            _timber(m,(x,side*219,46),(x,side*258,97),12,16,
                    mat=CEDAR,across=(1,0,0))
    for start, stop, half, mat in ((-37,-6,16,WOOD), (15,37,14,PLANKS)):
        _run(m,mat,[[mould(i/12,0)+Vector((0,y,h))
                    for y,h in ((-half,start),(half,start),(half,stop),(-half,stop))]
                    for i in range(-12,13)],start)
    # Leave the chassis close to the bilge. An empty space under an
    # overhanging bow or under the transom must stay empty at ankle height.
    for j in range(-12,12,2):
        s = (j+1)/12
        for a,b in ((0,.49),(.49,1)):
            p, q = mould(s,a,7), mould(s,b,8)
            middle = (a+b)/2
            lo,hi = (mould(i/12,middle).x for i in (j,j+2))
            m.block(((lo+hi)/2,0,(p.z+q.z)/2), (hi-lo+4,2*q.y,q.z-p.z+5))
    for x,z,w in ((-895,365,234),(933,506,76)):
        m.block((x,0,z),(75,w,234))



def _bulkheads(m):
    """Scribe the two ends to the fair curve, then cap and key them."""
    for s, outside in ((-1,21),(1,14)):
        for j in range(15):
            def seam(v):
                x,y,z = mould(s,v)
                y += 3.1
                return [(x-6,-y,z),(x+outside,-y,z),(x+outside,y,z),(x-6,y,z)]
            mat = (WOOD if j < 4 else PLANKS if j < 11 else
                   RED if j == 11 else BLUE if j < 14 else WOOD)
            m.loft(mat,[seam((j+.01)/15),seam((j+.99)/15)])
        x,y,z = mould(s,1)
        _timber(m,(x,-y-13,z),(x,y+13,z),18,32,across=(1,0,0),mat=WOOD)
        # Fasten a pair of cheeks to the backboard. The forward scarph
        # carries a tall stem post with a turned-back brass head.
        for side in SIDES:
            rails = []
            for k in range(11):
                v = .14+.087*k
                x,y,z = mould(s,v)
                x += 15 if s > 0 else -8
                y *= side*.7
                rails.append([(x+a,y+b,z) for a,b in ((-8,-7),(8,-7),(8,7),(-8,7))])
            _run(m,WOOD,rails,side)
        for j in (6,10,12,14):
            x,y,z = mould(s,(j+.5)/15)
            for side in SIDES:
                m.line(BRASS,[(x,side*.72*y,z),(x+s*(28 if s == 1 else 19),side*.72*y,z)],3.3,10)

    def stem(v):
        x,_,z = mould(1,v)
        return x+19,0,z

    for mat, a,b,half in ((WOOD,.015,1.115,17), (RED,.852,1.113,18), (BRASS,1.073,1.093,20)):
        path = []
        for i in range(1+max(1,round((b-a)*19))):
            x,_,z = stem(a+(b-a)*i/max(1,round((b-a)*19)))
            path.append([(x+dx,dy,z) for dx,dy in
                         ((-half,-half),(half,-half),(half,half),(-half,half))])
        _run(m,mat,path,22)
    # A slotted rudder head at the transom. Keep the spindle on axis.
    _timber(m,(-871,0,173),(-953,0,582),39,28,tip=1.19)
    for j in range(4):
        t = .21+j*.211
        x,z = -871-82*t,173+409*t
        _timber(m,(x+2,0,z-10),(x-2,0,z+10),44+j*1.6,38,mat=IRON)
        m.line(BRASS,[(x-16,0,z),(x-25,0,z)],5.7,10)


def _watchful_eye(m, side):
    """Carved bulwark appliqué. Build up the eye, lid and trailing flames
    on the actual flare of the bow, without a floating flat decal.
    """
    def at(x, y, d):
        return mould(.877+x/938,side*(.857+y/551),d)

    for r, d, base, mat, x in ((39,11,6.5,RED,0), (35.5,14,10,BRASS,0),
                               (30.8,16,13,LINEN,0), (20,18,15,WOOD,5),
                               (11,19,17,IRON,6), (4,20.3,18,LINEN,10)):
        profiles = []
        for height,radius in ((base,r),(d-1.1,r),(d,r-.9)):
            ring = []
            for i in range(28):
                t = -side*tau*i/28
                ring.append(at(x+radius*cos(t),.89*radius*sin(t)+(6 if r==4 else 0),height))
            profiles.append(ring)
        m.loft(mat,profiles)
    for mat, v, lift, width, depth, reach in ((RED,35,10,9,11,136),
                                               (BRASS,41,13,2,13,134),
                                               (RED,-25,-6,7,11,98)):
        rows = []
        for j in range(17):
            t = j/16
            x = 45-reach*t
            y = (v+lift*sin(pi*t)+4*sin(t*tau*1.65))*(.6+.4*sin(pi*t))
            w = width*(1.02-.98*t*t)
            rows.append([at(x,y+side*a,b) for a,b in
                         ((-w,7), (w,7), (w,depth), (-w,depth))])
        _run(m,mat,rows,depth)


def _deck(m):
    # Six transverse clamps are fitted. The open central bay still takes
    # the suspended timber. The after deck has been fitted out to the rail.
    v = .817
    for i in (-12,-10,-8,-6,-3,0,3,6,8,10,12):
        s = i/12
        x,y,z = mould(s,v,-8)
        _timber(m,(x,-y,z),(x,y,z),20,24,across=(1,0,0),mat=WOOD)
        for side in SIDES:
            _timber(m,mould(s,side*.641,-13),(x,side*(y-51),z-6),
                    16,19,across=(1,0,0),mat=PLANKS)
            m.turn(IRON,(x,side*(y-24)),[(z+7,3),(z+11.8,3)],8)
    for begin, end, count in ((-12,-6,13),(8,12,7)):
        for j in range(count):
            rows = []
            for k in range(begin,end+1):
                x,y,z = mould(k/12,v,-8)
                lo,hi = ((y-14)*(2*u/count-1) for u in (j,j+1))
                rows.append([(x,a,z+b) for a,b in ((lo+.46,9),(hi-.46,9),(hi-.46,16),
                        (hi-1.5,17),(lo+1.5,17),(lo+.46,16))])
            _run(m,CEDAR if j % 5 == 1 else PLANKS,rows,j)
    # Run a pair of staging boards right across the turn of the cargo bay.
    for j in range(3):
        rows = []
        for i in range(-6,9):
            x,_,z = mould(i/12,v,-8)
            y = 57+25*j
            rows.append([(x,y+u,z+h) for u,h in ((0,9),(24,9),(24,16),(0,16))])
        _run(m, PLANKS if j else CEDAR, rows, j)


def hull(m):
    _ways(m)
    for i in range(-12,13):
        _rib(m,i)
    _sides(m)
    _bulkheads(m)
    for side in SIDES:
        _watchful_eye(m,side)
    _deck(m)
