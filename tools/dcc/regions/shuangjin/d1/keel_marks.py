"""Five trade marks along Keel Lane. The fixing sits on the face of the fascia.

The ropemaker's splice, the boat under a flag and the bound sail hang at
the side of the opening. The chandler's shade straddles it, with only the
ends below the lintel. In centimetres, down and out from the suspension.
"""

from math import cos, pi, sin, tau

from build_shuangjin_doors_props import (
    BRASS, CORD, IRON, LINEN, PLANK, SIDES, WOOD,
)
from regions.shuangjin.d2.cartway import HONEY, INDIGO, REED, _ring
from regions.shuangjin.d2.cartway_signs import _binding, _bracket, _round


def _arm(m, w, y, ties):
    """Pin a roller between the two iron shoes. Turn up its ends."""
    for x in ties:
        _bracket(m,x,y-3)
    m.line(WOOD,[(-w/2,y,-11),(w/2,y,-11)],4.4,16)
    m.block((0,y,-11),(w-4,9,8))
    for hand in SIDES:
        x = hand*(w/2-4)
        m.line(BRASS,[(x+j*hand,y,-11) for j in (-3,-2,2,4)],
               (4.51,5.27,5.2,3.6),14)
        m.line(IRON,[(x,y,-15.8),(x,y,-5.9)],1.4,8)


def _seal(m, x, y, z, r, mark, sides=48):
    """Two readable faces, held in a chased bezel."""
    p = x,y,z
    _round(m,WOOD,*p,r,7.4,corners=sides)
    _ring(m,BRASS,p,r-.12,1.91,8.2,upright=True,cuts=sides)
    _ring(m,PLANK,p,r-2.12,2.33,8.7,upright=True,cuts=sides)
    _round(m,INDIGO,*p,r-3,9.3,mark=mark)
    m.block(p,(1.67*r,8.5,1.67*r))


def _drop(m, x, y, z, size=1):
    base = [(0,1.48),(4,3.55),(7,4.17),(10,3.8),(12,2.65),(19,2.66)]
    m.turn(WOOD,(x,y),[(z+h*size,r*size) for h,r in base],12)
    m.turn(BRASS,(x,y),[(z+h*size,r*size) for h,r in ((5,4),(7,4.61),(9,4.01))],12)


def rope(m):
    """Three strands follow a torus around the 福 tablet, spliced below."""
    y,z = -58,-66
    _arm(m,120,y,(-33,33))
    for h in SIDES:
        x = h*30
        _binding(m,x,y,-11,4.88)
        m.line(IRON,[(x,y,-14),(x,y,-22),(x-h*6,y,z+31)],1.78)
        m.line(BRASS,[(x,y,-17),(x,y,-23)],2.6)
    _seal(m,0,y,z,29,15,12)
    for j in range(3):
        path = []
        for i in range(157):
            a = tau*i/156
            b = j*tau/3+16*a
            r = 36+3.21*cos(b)
            path.append((r*cos(a),y+3.21*sin(b),z+r*sin(a)))
        m.line((CORD,HONEY,REED)[j],path,3.79,8)
    for hand in SIDES:
        m.block((hand*33,y,z),(14,12,39))
        for s in SIDES:
            m.block((hand*13,y,z+s*33),(30,12,13))
            x = hand*29
            m.box(WOOD,(x,y,z+s*11),(12,6.3,5.2),.61)
            m.line(BRASS,[(x,y-4.5,z+s*11),(x,y+4.5,z+s*11)],1.31)
        # A tucked bight below the splice and a binder at each throat.
        m.line(CORD,[(hand*18,y,z-32),(hand*6,y-6,-105),
                     (-hand*5,y+5,-115),(-hand*8,y,-124),
                     (-hand*11,y,-132)],(3.2,3.2,2.9,2.6,2.1))
        m.line(INDIGO,[(hand*8,y,-123),(hand*10,y,-129)],3.15)
    for j in range(4):
        m.turn(PLANK,(0,y),[(-115+j*2.3,9.05),(-113+j*2.3,9.2)],16)
    _drop(m,0,y,-135,1.14)


def _fly(m, x, y, w, h, phase, tone, trim, flag=False):
    """Hem the two faces and turn them over the batten.

    The short pennant has a swallow tail. The lower edge of the chandler's
    canvas is cut into a shallow scallop on the same grid as its binding.
    """
    cols = 20
    stops = [(pi*(i/8-.5),0) for i in range(9)]
    stops.extend((pi/2,j/24) for j in range(1,25))
    arc = [(4.63*(a+pi/2)+(h-11)*t)/(4.63*pi+h-11) for a,t in stops]
    rows = len(stops)
    first,start = len(m.vertices),len(m.faces)

    def point(u, j, side):
        a,t = stops[j]
        r = 4.65+.36*side
        if flag:
            cut = 28*(1-abs(2*u-1))
            flare = 1-.16*t
        else:
            cut = 5.35*cos(3*tau*u)+1.6*sin(pi*u)
            flare = .92+t*.08
        wave = 2.74*sin(u*tau*2+phase+.49*t)+1.5*sin(5*tau*u+2*phase-.61*t)
        return (x+w*(u-.5)*flare+1.16*t*t*sin(t+phase),
                y-r*sin(a)-3.82*sin(2.2*t)+t*wave,
                -11+r*cos(a)-(h-11)*t+cut*t**3)

    m.shell(tone,cols,arc,point)
    for side in range(2):
        for i in range(rows-1):
            for j in range(cols):
                f = start+(side*(rows-1)+i)*cols+j
                if j in (1,cols-2) or i in (10,rows-4,rows-2):
                    a,b,c,d = trim[1]
                    m.mats[f] = trim
                    uv = []
                    for p in m.faces[f]:
                        row,col = divmod(p-first,cols+1)
                        uv.append((a+(c-a)*arc[row%rows],1-b-(d-b)*col/cols))
                    m.uvs[f] = uv
    for i in range(first,len(m.vertices)):
        row,col = divmod(i-first,cols+1)
        t = stops[row%rows][1]
        m.weights[i] = t**1.56*(.91+.09*cos(tau*col/cols))


def boat(m):
    """A plank-built cross section and a two-pointed signal flag."""
    y = -70
    _arm(m,141,y,(-42,38))
    _fly(m,-48,y,31,154,1.4,INDIGO,LINEN,flag=True)
    x,z = 16,-65
    for h in SIDES:
        u = x+h*34
        _binding(m,u,y,-11,4.8)
        m.line(CORD,[(u,y,-14),(u,y,-23),(x+h*22,y,-44)],1.83)
        m.turn(BRASS,(u,y),[(-21,2.34),(-17,2.8),(-14,2.2)],12)
    _seal(m,x,y,z,33,8)
    # The trough is cut into strakes. A black shoe runs down the keel.
    for h in SIDES:
        def beam(dx,dz):
            return x+h*dx,y,z+dz
        m.line(WOOD,[beam(48,-5),beam(39,-28),beam(28,-38),beam(14,-45),
                     beam(0,-49)],(3.2,4.6,5.3,4.8,5.3),10)
        for j in range(3):
            m.line((PLANK,HONEY,WOOD)[j],
                   [beam(0,-41+j*6),beam(21,-36+j*6),
                    beam(35,-27+j*6),beam(43,-13+j*5)],3.35,8)
        for i in (0,1):
            u = x+h*(34+7*i)
            m.line(BRASS,[(u,y-5,z-27+i*10),(u,y+5,z-27+i*10)],1.52,10)
        m.block((x+h*38,y,z-21),(13,8,29))
    m.line(IRON,[(x-6,y,z-47),(x+6,y,z-47)],4.27,12)
    m.block((x,y,z-40),(48,10,16))
    _drop(m,x,y,-132,1.18)


def sail(m):
    """Two ochre bound edges keep the sail board's camber in the battens."""
    y = -50
    # One wide bracket sits outside the carved key on the loft fascia.
    _arm(m,118,y,(-13,))
    # Each batten hangs lower towards the leech. At the tack the heel
    # of the small mast is tenoned into the bottom rail.
    def sail_point(u, t, side=0):
        return (-33+12*t+u*(45+t*29),
                y+1.74-6.4*sin(pi*u)+.79*side,
                -30-83*t+u*(11-12*t))
    m.shell(LINEN,16,[i/16 for i in range(17)],
            lambda u,j,side: sail_point(u,j/16,-side))

    def batten(t, side):
        return [sail_point(i/12,t,side) for i in range(13)]
    for side in SIDES:
        for i in range(5):
            m.line(PLANK if i in (0,4) else REED,
                   batten(i/4,side),2.32 if i in (0,4) else 1.31)
        for u in (0,1):
            m.line(INDIGO,[sail_point(u,0,side),sail_point(u,1,side)],2.44)
    m.line(WOOD,[(-36,y,-9),(-18,y,-126)],(2.85,4.61),14)
    for i in range(6):
        x,b,z = sail_point(.012,i/5)
        m.line(BRASS,[(x,b-6,z),(x,b+4,z)],1.14,10)
    _binding(m,-36,y,-11,4.82)
    _binding(m,18,y,-11,4.82)
    m.line(CORD,[(18,y,-12),(13,y,-20),sail_point(.98,.05)],1.08)
    m.line(CORD,[(-36,y,-13),(-44,y,-63),(-33,y,-107),(-21,y,-112)],1.48)
    _drop(m,-18,y,-136,.87)
    _seal(m,5,y-6,-70,26,3,8)
    m.block((-27,y,-69),(14,8,109))
    m.block((6,y,-49),(44,7,45))
    m.block((15,y,-97),(63,7,34))


def net(m):
    """A wet net dries point down with a lead on each lower corner."""
    y = -69
    _arm(m,140,y,(-34,34))

    def knot(i, j):
        t = j/10
        return (i*10*(1-.18*t)+3*t,
                y-(8+t*2)*(1-(i/6)**2)*sin(t*pi),
                -17-j*10-6*(1-(i/6)**2))
    for i in range(-6,7,2):
        x,b,z = knot(i,0)
        _binding(m,x,y,-11,4.92,2)
        m.line(CORD,[(x,y,-13),(x,b,z-2)],1.58)
        x,b,z = knot(i,10)
        m.turn(IRON,(x,b),[(z-9,2.7),(z-7.5,3.6),(z-3,3.4),(z+1,1.31)],10)
    for j in range(10):
        for i in range(-6+j%2,7,2):
            for hand in SIDES:
                if abs(i+hand)<=6:
                    m.line(CORD,[knot(i,j),knot(i+hand,j+1)],.72,6)
    for side in SIDES:
        # Cork floats threaded on both selvedges.
        m.line(HONEY,[knot(6*side,j) for j in range(0,11,2)],1.86,10)
        for j in (2,5,8):
            x,b,z = knot(6*side,j)
            m.turn(REED,(x,b),[(z-8,1.79),(z-4,4.72),(z,5.1),
                               (z+4,4.72),(z+8,1.79)],12)
            m.turn(INDIGO,(x,b),[(z-1.9,5.21),(z+2,5.19)],12)
        m.line(PLANK,[knot(6*side,10),knot(0,10)],1.57)
        m.block((side*43,y-2,-69),(28,9,93))
    _seal(m,0,y-10,-65,32,13)
    _drop(m,3,y,-149,1.24)
    m.block((1,y-4,-112),(53,8,19))


def chandler(m):
    """The 舟行 guild mark on two cut ends below a plaited head rail."""
    y = -69
    _arm(m,476,y,(-205,-111,0,111,205))
    m.box(WOOD,(0,y+6,-6),(457,10,11),.73)
    m.box(PLANK,(0,y-1,-5.6),(449,4.6,5.6),.49)
    m.box(BRASS,(0,y-5,-10.2),(451,1.8,1.6),.21)
    for i in range(-7,8):
        x = i*17
        for hand in SIDES:
            m.line(HONEY,[(x+hand*j,y-5.5,z) for j,z in ((0,-15),(4,-11),(8.5,-14))],
                   1.35,6)
    for hand in SIDES:
        x = 184*hand
        _fly(m,x,y,88,114,1.1*hand,INDIGO,LINEN)
        for s in SIDES:
            a = x+s*29
            # Let the two collars stand proud of the canvas return.
            _binding(m,a,y,-11,5.59)
            m.line(CORD,[(a,y-5,-10),(a,y-10,-23),
                         (x+s*19,y-14,-41)],1.7)
            m.line(BRASS,[(a,y-7,-16),(a,y-9,-24)],2.47)
        _seal(m,x,y-15,-62,32,8 if hand>0 else 9,12)
        for i in range(12):
            a = tau*(i+.5)/12
            u,h = x+29.57*cos(a),-62+29.57*sin(a)
            m.line(BRASS,[(u,y-20,h),(u,y-18.6,h)],1.06,8)
        _drop(m,x,y-15,-111,1.04)


BUILDERS = {
    "SM_Trade_Sign_47": rope,
    "SM_Trade_Sign_48": boat,
    "SM_Trade_Sign_49": sail,
    "SM_Trade_Sign_50": net,
    "SM_Trade_Sign_51": chandler,
}
