"""Courtyard plantings and resting places along the D1 quays.

Dimensions in cm from the dressed stone below each well. The large trees
and stands of bamboo come from the foliage plan. Leave a clear core for
their trunks and enough depth to bury the inclined cut at the root.
"""
from math import cos, pi, sin, sqrt, tau
from random import Random

from mathutils import Vector

from build_shuangjin_doors_props import (
    BLUE, CANE, SIDES, STRAW, TEA, WOOD, cell,
)


GRANITE = (3, None)
CORD = cell(5, 2)
CREAM = cell(4, 2)
CELADON = cell(0, 2)
RUST = cell(3, 2)
INK = cell(7, 2)
Z = Vector((0, 0, 1))


def _stock(u, v, size):
    """A small unbroken patch on the 2048 px Household plate."""
    return 2, tuple(p/2048 for p in (u-size, v-size, u+size, v+size))


LEAVES = (_stock(1281, 1636, 11), _stock(1447, 1568, 12),
          _stock(1305, 1756, 13), _stock(1058, 1574, 11))
SAFFRON = _stock(93, 1577, 13)
TANGERINE = _stock(285, 1706, 5)


def _dir(angle):
    return Vector((cos(angle), sin(angle), 0))


def _frond(m, mat, base, forward, up, bend, length, width):
    """A tapering blade. Cup each section around a narrow central fold."""
    outward = up.cross(forward).normalized()
    profiles = []
    first = len(m.vertices)
    for j, breadth in enumerate((.25, .91, 1, .63, .045)):
        t = j/4
        mid = base+length*(forward*t+up*(bend*t*(1-t)))
        normal = (forward+up*(bend*(1-2*t))).cross(outward).normalized()
        w = breadth*width
        profiles.append((mid-up*.12, mid+outward*w+normal*(w*.24),
                         mid+normal*.14, mid-outward*w+normal*(w*.24)))
    start = len(m.faces)
    m.loft(mat, profiles)
    # Use a continuous strip of color across the growing blade. A separate
    # little square at every joint reads as bands across the leaf.
    a, b, c, d = mat[1]
    for j in range(5):
        for k in range(4):
            m.weights[first+4*j+k] = .34*(j/4)**2
            if j == 4:
                continue
            u = (a+c)/2
            v = 1-d+(d-b)*j/4
            width_uv = (c-a)/2
            l, r = (u-width_uv,u) if k in (0, 1) else (u,u+width_uv)
            if k in (0, 3):
                l, r = r, l
            m.uvs[start+2+4*j+k] = [(l,v),(r,v),(r,v+(d-b)/4),(l,v+(d-b)/4)]


def _bloom(m, at, angle, size, mat):
    """Six flared petals held just clear of the stem."""
    m.line(SAFFRON, [at-Z*size*.4,at+Z*size*.62], size*.32, 6)
    for j in range(6):
        out = _dir(angle+tau*j/6)
        across = Z.cross(out)
        top = at+size*(out+Z*(.8 if j % 2 else 1.14))
        side = across*size*.46
        tip = top+size*(out*.22-Z*.077)
        mid = at.lerp(top, .56)+out*size*.16
        ring = [at-out*size*.1-Z*.26*size, mid-side, top-side*.67,
                tip, top+side*.67, mid+side]
        ids = m.points([*ring, mid+Z*.11*size, mid-Z*.19*size])
        for k in range(6):
            m.face(mat, [ids[6], ids[(k-1) % 6], ids[k]])
            m.face(mat, [ids[7], ids[k], ids[(k-1) % 6]])


def _lilies(m, rng, base, spread, color, size=1):
    """A fan of rain lilies with their tips bent to the outside of the bed."""
    at = Vector(base)
    out = _dir(spread)
    for i in range(8):
        axis = _dir(spread+rng.uniform(-1.82, 1.82))
        lean = rng.uniform(.17, 1.29)
        forward = axis*sin(lean)+Z*cos(lean)
        up = Z*sin(lean)-axis*cos(lean)
        _frond(m, rng.choice(LEAVES), at+axis*.46, forward, up, .81,
               size*rng.uniform(21, 45), size*rng.uniform(1.2, 3.5))
    for i in range(2):
        axis = _dir(spread+i*2.94)
        tip = at+size*(out*4+axis*6+Z*rng.uniform(34, 52))
        m.line(LEAVES[1], [at, at.lerp(tip,.54)-out*1.3, tip], .48*size, 5)
        _bloom(m, tip, spread+i*2.81, size*rng.uniform(3.46, 5.28), color)


def _bank(m, rng, base, angle, count=1):
    """River shingle in the gaps, with low sprays running over the edges."""
    p = Vector(base)
    out, across = _dir(angle), _dir(angle+pi/2)
    for _ in range(3):
        q = p+out*rng.uniform(-4,3)+across*rng.uniform(-8.5,8.5)
        radius = rng.uniform(2.35,6.34)
        tilt = rng.uniform(-.4,.4)
        m.loft(rng.choice((GRANITE,INK,TEA,GRANITE)),[
            [q+out*(radius*(.66*w*cos(i*tau/7)+tilt*h))+
             across*(radius*w*sin(i*tau/7))+Z*r for i in range(7)]
            for r,w,h in ((-1.3,.79,0),(.83,1,.17),(.64*radius,.51,.66))])
    for i in range(count):
        root = p+across*(i-.5*(count-1))*9-Z*1.21
        for j in range(5):
            a = angle+1.24*j+rng.uniform(-.2,.2)
            lean = rng.uniform(.24,1.19)
            d = _dir(a)
            forward = d*cos(lean)+Z*sin(lean)
            _frond(m,rng.choice(LEAVES),root,forward,Z*cos(lean)-d*sin(lean),
                   rng.uniform(.74,1.31),rng.uniform(9,26),rng.uniform(2.9,5.44))


def _ashlar(m, angle, inside, outside, bottom, height, stock):
    """Mitred forty-five degree segment, lifted arris and a fine bed joint."""
    axis, across = _dir(angle), _dir(angle+pi/2)
    def ring(d, z):
        return [r*axis+v*((sqrt(2)-1)*r-.35-d)*across+z*Z
                for r,v in ((inside+d,-1), (outside-d,-1), (outside-d,1), (inside+d,1))]
    m.loft(stock, [ring(.67,bottom), ring(0,bottom+.67),
                   ring(0,bottom+height-1.06), ring(1.06,bottom+height)])


def _octagon(m):
    """The ferrymen's seat. A wide flat rail slopes back to the tree."""
    rng = Random(193)
    for r, z, top in ((145,0,9), (136,8.2,31.4)):
        m.loft(GRANITE, [[Z*h+_dir(tau*(j+.5)/8)*radius for j in range(8)]
                          for h,radius in ((z,r-1.7),(z+1.4,r),(top-1,r),(top,r-1.6))])
    m.turn(TEA, (0,0), [(28,110),(32,111),(34,103)], 24)
    for i in range(8):
        t = tau*i/8
        _ashlar(m, t, 88, 141, 31.25, 4.5, GRANITE)
        _ashlar(m, t, 93, 115, 35.65, 5.6, WOOD)
        _ashlar(m, t, 115.75, 141, 35.65, 5.6, WOOD)
        for side in SIDES:
            p = _dir(t)*128+_dir(t+pi/2)*35*side
            m.turn(INK, p[:2], [(39.9,1.66),(41.51,1.66)], 8)
        if i in (0, 1, 2, 3, 4):
            for j in (-1, 0, 1):
                p = _dir(t+j*.24)*83+Z*31.9
                _lilies(m, rng, p, t, CREAM if i % 3 else TANGERINE, .78 if j else 1.06)
    for j in range(29):
        a = j*tau/29
        _bank(m,rng,(*(_dir(a)*rng.uniform(74,82))[:2],34),a,1 if sin(a)>-.25 else 0)
    # The three pairs share a large centre. A single square would block
    # the diagonal approach to the edge of the seat.
    m.block((0,0,20.5),(198,198,41))
    for s in SIDES:
        m.block((113*s,0,20.5),(54,122,41))
        m.block((0,113*s,20.5),(122,54,41))
        m.block((s*91,0,20.5),(50,168,41))
        m.block((0,s*91,20.5),(168,50,41))


def _square(m, wide):
    # Through-stones alternate at the corners and catch a smaller top cap.
    w, d = (123, 132) if wide else (110, 110)
    m.box(GRANITE,(0,0,4),(w*2-2,d*2-2,8),1.4)
    m.box(TEA,(0,0,16.25),(2*w-25,2*d-25,19.5),1.8)
    for j in range(3):
        for sign in SIDES:
            deep = 18 if j>0 else 15
            inset = (5,6,0)[j]
            length = w-inset
            width = d-inset
            z = (12.4,21.85,30.62)[j]
            # Wide coping overhang on all four faces.
            h = (9.3,9.8,8)[j]
            m.box(GRANITE, (0,sign*(width-deep/2),z),
                  (2*length-.64-(2*deep if j==1 else 0),deep,h),1.25)
            m.box(GRANITE, (sign*(length-deep/2),0,z),
                  (deep,2*width-.64-(2*deep if j!=1 else 0),h),1.25)
    m.block((0,0,17.25),(w*2-1,d*2-1,34.5))
    rng = Random(156 if wide else 685)
    for side in SIDES:
        for i in (-1,0,1):
            y = 64*i
            x = side*(w-32+rng.uniform(-4,4))
            _lilies(m,rng,(x,y,24), (0 if side>0 else pi)+i*.56,
                    CREAM if wide else SAFFRON, rng.uniform(.89,1.25))
    for i in range(-2,3):
        _lilies(m,rng,(i*33,d-34,24),pi/2-i*.33,TANGERINE if wide else CREAM,.93)
    for side in SIDES:
        for j in range(8):
            _bank(m,rng,(side*(w-29+rng.uniform(-4,5)),21*j-77,26),
                  pi if side<0 else 0,1+int(j%3==1))
        for j in range(7):
            _bank(m,rng,(22*j-66,side*(d-33),26),side*pi/2,1 if side==1 else 0)
    # A sun-warmed wooden ledge for a pot, dipper or pruning knife.
    m.box(WOOD,(0,-d+9,37.2),(2*w-14,18,5.8),.92)
    m.block((0,-d+9,37.2),(2*w-14,18,5.8))
    if wide:
        _water_jar(m)
    else:
        # The pruner has pinned the ends of two split bamboo rails.
        for side in SIDES:
            for y in (-65,70):
                x = side*84
                m.line(CANE,[(x,y,24),(x+side*6,y,82)],3.6,9)
                m.line(CORD,[(x+side*5,y,70),(x+side*5,y,77)],4.25,9)
            m.line(STRAW,[(side*92,-79,72),(side*92,84,72)],2.9,9)
            m.block((side*89,2,58),(11,156,47))


def _water_jar(m):
    """A public crock with a bamboo dipper laid across its lip."""
    x, y, z = -38, -93, 25.8
    m.turn(CELADON, (x,y), [(z,13), (z+2,13.5), (z+7,14), (z+25,20),
                            (z+35,19.7), (z+41,17), (z+42,18), (z+45,17.7),
                            (z+45,15), (z+40,15),(z+35,17.5),(z+4,11)],24)
    m.turn(BLUE,(x,y),[(z+20,18.4),(z+26,20.42),(z+28,20.48)],24)
    m.turn(INK,(x,y),[(z+32,17.8),(z+34,17.78)],24)
    m.turn(CANE,(x-17,y),[(z+44.81,4),(z+49,7),(z+53,7),(z+53,5.7),(z+46,3.5)],12)
    m.line(CANE,[(x-13,y,z+48.1),(x+44,y-5,z+44.62)],1.66,8)
    m.block((x,y,z+22),(37,37,44))



def _cane(m, start, end, radius):
    a, b = Vector(start), Vector(end)
    m.line(CANE,(a,b),radius,8)
    step = (b-a).normalized()*.53
    courses = round((b-a).length/31)
    for i in range(courses):
        at = a.lerp(b,(i+.27)/courses)
        m.line(STRAW,(at-step,at+step),radius*1.09,8)


def _binding(m, base, radius):
    x, y, z = base
    for j in range(3):
        # Hand-laid binding touches the two crossing canes on either face.
        m.line(CORD,[(x+radius*cos(i*tau/12),y+radius*sin(i*tau/12),
                     z+.76*(j-1)+1.72*cos(i*tau/12)) for i in range(13)],.63,5)


def _canes(m, screen):
    """Bank a timber crib with dressed stone. Save the offcuts for a trellis."""
    rng = Random(2517 if screen else 803)
    w, d = (117, 112) if screen else (105, 105)
    m.box(GRANITE,(0,0,4),(2*w,2*d,8),1.41)
    m.box(TEA,(0,0,16),(2*w-24,2*d-24,19),.84)
    for sign in SIDES:
        for j in range(3):
            level = 12+j*8
            m.box(WOOD,(0,sign*(d-7),level),(2*w-4,9,8.6),.88)
            m.box(WOOD,(sign*(w-7),0,level),(9,2*d-24,8.6),.88)
        for hand in SIDES:
            x, y = sign*(w-7), hand*(d-7)
            m.box(WOOD,(x,y,23),(13,13,32),.98)
            m.box(INK,(x,y,34),(13.74,13.74,3.96),.52)
            m.line(CORD,[(x,y-9,17),(x,y+9,17)],2,8)
    m.block((0,0,16),(2*w-3,2*d-3,32))
    levels = (60,107,154) if screen else (47,76)
    for i in range(-2,3):
        x = i*(w-22)/2
        high = levels[-1]+6+3*cos(i+2)
        _cane(m,(x,d-14,24),(x,d-14,high),3)
        for z in levels:
            _binding(m,(x,d-16,z),4.54)
    for z in levels:
        _cane(m,(-w+8,d-18,z),(w-8,d-18,z),2.8)
    m.block((0,d-15,(levels[-1]+38)/2),(2*w-19,10,levels[-1]-21))
    if screen:
        for i in range(4):
            x = -w+22+i*(w-22)/2
            end = x+(w-22)/2
            _cane(m,(x,d-21,26),(end,d-21,105),1.92)
            _cane(m,(end,d-22,26),(x,d-22,105),1.83)
    else:
        for i in range(-3,4):
            _cane(m,(i*23,d-21,26),(i*23+15,d-21,77),1.92)
    for sign in SIDES:
        for y in (-46, 0, 38):
            _lilies(m,rng,(sign*(w-26),y,23.8),pi/2+sign*1.64,
                    TANGERINE if screen else CREAM,rng.uniform(.74,1.13))
    for side in SIDES:
        for j in range(8):
            _bank(m,rng,(side*(w-28),20*j-71,25.5),pi if side<0 else 0)
        for j in range(7):
            _bank(m,rng,(19*j-57,side*(d-33),25.5),side*pi/2)
    # Bound cuttings set on top of the low ladder of the crib.
    if not screen:
        for i in range(5):
            y = -d+9.5+5.25*cos(tau*i/5)
            z = 37+4.86*sin(tau*i/5)
            _cane(m,(-71-i,y,z),(70-4*i,y,z),2.8)
        for x in (-44,36):
            for j in (-1.5,0,1.5):
                m.line(CORD,[(x+j,-d+9.5+8*cos(i*tau/12),37+8*sin(i*tau/12))
                             for i in range(13)],1.06,6)
        m.block((0,-d+10,36),(136,14,13))
    for i in range(-1,2):
        _lilies(m,rng,(i*41,-d+24,23.5),-pi/2, CREAM if screen else SAFFRON, .83)


def _vine(m, rng, x):
    """A bean vine winding round its own cane, with joined pairs of leaves."""
    end = 174-abs(x)*.28
    _cane(m,(x,14,25),(x+12,25,end+3),2.1)
    trail = []
    for i in range(33):
        t = i/32
        p = Vector((x+12*t+2.5*cos(.96*i), 14+11*t+2.5*sin(.96*i), 24+t*(end-24)))
        trail.append(p)
        if i<=3 or i%2:
            continue
        a = -pi/2 + (-1 if i % 4 else 1)*rng.uniform(1.05,2.31)
        axis = _dir(a)
        for f in SIDES:
            leaf = axis*.91+Z*(.38 if f>0 else -.4)
            _frond(m,rng.choice(LEAVES),p,leaf,(Z-leaf*leaf.z).normalized(),
                   .69, rng.uniform(12,21),rng.uniform(3.4,6.1))
        if i in (8,16,20,28):
            tip = p-Z*2+axis*7
            m.line(LEAVES[2],(p,tip),.68,5)
            _bloom(m,tip,a,4.75,CREAM if x>0 else TANGERINE)
    m.line(LEAVES[1],trail,.83,6)


def _trellis(m):
    """Shallow bed for alley ends, with the open weave above a row of lilies."""
    rng = Random(2586)
    m.box(GRANITE,(0,0,6),(208,74,12),1.98)
    m.box(TEA,(0,0,18),(187,56,18),.75)
    for side in SIDES:
        for j in range(2):
            m.box(WOOD,(0,side*31.5,16.8+9.4*j),(203,8,10),1)
            m.box(WOOD,(side*97,0,16.8+9.4*j),(8,55,10),1)
        m.box(WOOD,(side*85,27,93),(7,8,164),1)
        m.box(INK,(side*85,27,170),(7.82,8.6,4),.42)
        for x in (-66, 64):
            m.box(WOOD,(x,side*34,23),(7,6,22),.52)
    for z in (62,96,130,158):
        _cane(m,(-90,23,z),(90,23,z),2.34)
        for side in SIDES:
            _binding(m,(side*85,25,z),4.17)
    for x in (-69,-30,12,54):
        _vine(m,rng,x)
    for x in range(-72,85,18):
        _lilies(m,rng,(x,-13,24),-pi/2+rng.uniform(-1,1),
                CREAM if x%4 else SAFFRON, rng.uniform(.74,1.04))
    for i in range(-4,5):
        _bank(m,rng,(i*20,-13,27),-pi/2)
    m.block((0,0,15),(206,72,30))
    m.block((0,24,102),(175,15,142))


def _pot(m, rng, xyz, r, glaze, petal):
    """Foot ring, broad shoulder and a rolled lip at the soil line."""
    x, y, z = xyz
    m.turn(glaze,(x,y),[(z+h*r,w*r) for h,w in (
        (0,.57),(.09,.62),(.16,.56),(.32,.74),(.8,1),
        (1.14,.93),(1.19,1.04),(1.31,1.02),(1.32,.87),(.85,.83))],18)
    m.turn(TEA,(x,y),[(z+r,.89*r),(z+1.21*r,.923*r)],18)
    for h,w in ((.20,.61),(1.12,.951)):
        m.turn(INK if glaze!=INK else CREAM,(x,y),
               [(z+h*r,(w+.02)*r),(z+(h+.053)*r,(w+.036)*r)],18)
    for j in range(5):
        t = j*tau/5+x
        at = Vector((x,y,z+1.1*r))+_dir(t)*r*.49
        _lilies(m,rng,at,t,petal,rng.uniform(.029,.046)*r)
    m.block((x,y,z+.59*r),(1.8*r,1.8*r,1.18*r))


def _nursery(m):
    """Returned wooden crates used as a tiered display for potted flowers."""
    rng = Random(878)
    m.box(GRANITE,(0,0,4),(171,96,8),2.36)
    for side in SIDES:
        x = side*38
        high = 44 if side<0 else 67
        for hand in SIDES:
            for sign in SIDES:
                m.box(WOOD,(x+hand*31,16+sign*21,(8+high)/2),(6,7,high-8),.6)
            m.box(WOOD,(x+hand*27,16,high-2.4),(6,50,5.1),.71)
            for j in range(3):
                m.box(WOOD,(x+hand*31,16,13+j*(high-20)/2), (5,41,8),.71)
        for i in range(4):
            m.box(WOOD,(x,-8,10+(high-10)*(i+.5)/4),(67,5,(high-10)/4-.84),.44)
            m.box(WOOD,(x,16+(i-1.5)*13,high+1.8),(71,12.25,4),.67)
        m.block((x,16,(12+high)/2),(69,50,high-4))
        _pot(m,rng,(x,15,high+3.73),23 if side<0 else 20,
             INK if side<0 else CELADON, CREAM if side>0 else SAFFRON)
    for i in range(3):
        _pot(m,rng,(-54+i*44,-28,7.89), (16,13,17)[i],
             (RUST,CELADON,BLUE)[i], TANGERINE if i!=1 else CREAM)


def wharf_garden(m):
    if m.number == 0:
        _octagon(m)
    elif m.number in (1,2):
        _square(m,m.number==2)
    elif m.number in (3,4):
        _canes(m,m.number==4)
    elif m.number == 5:
        _trellis(m)
    else:
        _nursery(m)
