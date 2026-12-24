"""The repair stocks behind the D1 wharf. Handed for the view from Keel Lane.

+X runs from transom to stem. +Y is the stripped side. A fresh piece of
timber lies on the thwart, between the last caulked seam and the open shell.
On the adjacent stone bed a battened sail dries on a high yard.
"""
from math import cos, pi, sin, tau

from mathutils import Vector

from build_shuangjin_doors_props import (
    BLUE, BRASS, CORD, IRON, LINEN, SACK, SEAM, SIDES, WOOD,
)
from regions.shuangjin.d1.quay_freight import FRESH_CUT, _binding, _timber


def _section(s, v, skin=0):
    """Fair a flared, flat-bottomed hull through the frame stations.

    s runs -1 to 1, v from the keel to either sheer. Positive skin
    measures out from the sawn rib to the outside of a plank.
    """
    angle = 1.31*v
    bottom = 38+19*s*s+11*max(s,0)**3
    sheer = 138+24*s*s+13*max(s,0)**4
    half = 96-57*s*s-26*max(s,0)**4
    return Vector((252*s+(8+12*s)*v*v,
                   half*sin(angle)/sin(1.31)+skin*sin(angle),
                   bottom+(sheer-bottom)*(1-cos(angle))/(1-cos(1.31))-skin*cos(angle)))


def _rib(m, s, mat):
    # A solid oak floor in the turn of the bilge. Round over the edges
    # under the rowing seats, leaving square shoulders against the planks.
    rings = []
    for i in range(-12,13):
        v = i/12
        rings.append([_section(s+dx/252,v,b) for dx,b in (
            (-3.3,-7.8),(3.3,-7.8),(4.4,-6.7),(4.4,.55),(-4.4,.55),(-4.4,-6.7),
        )])
    m.loft(mat,rings)


def _strake(m, mat, lower, upper, start=-1, end=1, inner=-.28, outer=4.1):
    """Saw a continuous bevelled plank. The bent outer face carries end pins."""
    inset = min(.005,(upper-lower)/5)
    points = ((lower,inner),(lower,outer-.78),(lower+inset,outer),
              (upper-inset,outer),(upper,outer-.78),(upper,inner))
    rings = []
    for i in range(25):
        s = start+(end-start)*i/24
        rings.append([_section(s,v,d) for v,d in points])
    start_face = len(m.faces)
    m.loft(mat,rings)
    if mat==BLUE:
        # Follow the hull rather than projecting the gold pinstripe in
        # world space. House the return in the upper blue selvedge.
        for j in range(24):
            i = start_face+2+j*len(points)
            for face in range(i,i+len(points)):
                m.uvs[face] = [(.262,.196),(.262,.201),(.478,.201),(.478,.196)]
            m.uvs[i+3] = [(.262,.111),(.262,.151),(.478,.151),(.478,.111)]


def _spike(m, s, v, depth, mat=IRON):
    p = _section(s,v,depth-.74)
    q = _section(s,v,depth+.42)
    m.line(mat,(p,q),1.12,7)


def _transom(m):
    # The backboard is scribed into the arc of the last frame. Split it
    # along the grain, and bridge the middle with a raised tiller cheek.
    for i in range(7):
        def plank(v):
            x,y,z = _section(-1,v)
            return [(x-7,-y,z),(x+2,-y,z),(x+2,y,z),(x-7,y,z)]
        m.loft(FRESH_CUT if i==4 else WOOD,
               [plank(max(.012,(i+.008)/7)),plank((i+.992)/7)])
    a,b = _section(-1,-1),_section(-1,1)
    _timber(m,a+Vector((-1,-6,0)),b+Vector((-1,6,0)),9,16,across=(1,0,0))
    _timber(m,(-266,0,87),(-266,0,169),8,15,mat=FRESH_CUT)
    for side in SIDES:
        _timber(m,(-266,side*19,109),(-269,side*29,161),4,5,mat=IRON,edge=.48)
        for z in (116,144,158):
            m.line(BRASS,[(-268,side*5,z),(-271,side*5,z)],1.4)
            y = side*(19+(z-109)*10/52)
            m.line(IRON,[(-258,y,z),(-269.8,y,z)],1.15)
            m.line(BRASS,[(-269.6,y,z),(-271.4,y,z)],1.72)
    # The raked stem closes the ends of the two garboards and rises out
    # of the gunwale. Its iron rubbing shoe turns over the end grain.
    for j in range(4):
        def forward(v):
            x,y,z = _section(1,v)
            return [(x-3,-y,z),(x+6,-y,z),(x+6,y,z),(x-3,y,z)]
        m.loft(WOOD,[forward(max(.018,j/4)),forward((j+1)/4)])
    _timber(m,(254,0,63),(281,0,184),12,15,mat=FRESH_CUT,tip=1.35)
    _timber(m,(277.5,0,164),(282.5,0,187),17,22,mat=IRON)
    for side in SIDES:
        m.line(BRASS,[(279,9*side,175),(279,12*side,175)],3.4,12)


def _ways(m):
    # The transverse stocks sit on the decking, the cradles bear on the
    # turn of the bilge, and the dogs land on braced shores at three ribs.
    for i in (-3,0,3):
        x = 51*i
        m.box(WOOD,(x,0,7),(29,246,14),1.3)
        m.block((x,0,7),(28,245,14))
        s = x/252
        height = _section(s,0).z-13
        m.box(FRESH_CUT,(x,0,6.5+height/2),(25,49,height-12),1)
        for side in SIDES:
            start = _section(s,side*.47,3.2)
            shoe = Vector((x,side*76,12))
            _timber(m,shoe,start,17,13,across=(1,0,0))
            _timber(m,shoe+Vector((0,0,2)),(x,side*19,16),13,7,
                    mat=FRESH_CUT,across=(1,0,0),tip=.3)
            toe = (x,side*111,12)
            end = _section(s,side*.785,1)
            _timber(m,toe,end,13,10,across=(1,0,0),tip=.87)
            m.box(IRON,(x,side*113,15.3),(16,12,4),.64)
            _timber(m,(x,side*75,15),end.lerp(Vector(toe),.39),6,10,
                    mat=FRESH_CUT,across=(1,0,0))
            m.block((x,side*93,45),(15,33,68))
    # Split collision along the shape of the sheer rather than enclosing
    # the stock in one full-width rectangle at the level of the player's head.
    for x,w,d,z in ((-220,81,118,156),(-147,74,173,147),(0,222,199,139),
                    (148,75,170,148),(214,58,116,156),(259,37,53,175)):
        m.block((x,0,(z+36)/2),(w,d,z-36))


def _thwarts(m):
    for i in (-3,0,3):
        s = i*.2
        x,y,z = _section(s,.78,-5)
        _timber(m,(x,-y-3,z),(x,y+3,z),6.7,29,mat=FRESH_CUT,across=(1,0,0))
        for side in SIDES:
            end = (x,side*(y-27),z-.7)
            _timber(m,_section(s,.61*side,-3),end,7,6,across=(1,0,0))
            for u in (-9,9):
                m.turn(IRON,(x+u,side*(y-10)),((z+2.7,1.2),(z+3.8,1.2)),8)
    # A caulking mallet and a wedge on the amidships thwart. Set the
    # wedge iron into the board so it sits on both the toe and the heel.
    x,_,z = _section(0,.78,-5)
    top = z+3.35
    _timber(m,(x-7,4,top+1.9),(x+4,49,top+3.4),4.4,4.5,mat=WOOD,tip=.7)
    m.line(FRESH_CUT,[(x-6,45,top+5),(x+13,40,top+5)],5.15,14)
    for t in (.12,.83):
        def at(u):
            return x-6+19*u,45-5*u,top+5
        m.line(IRON,[at(t),at(t+.09)],5.35,14)
    _timber(m,(x+5,-37,top+1),(x+9,-5,top+1.7),3,5,mat=IRON,tip=.6)
    _timber(m,(x+8,-13,top+1.8),(x+11,1,top+1.9),4,4,mat=FRESH_CUT)


def skiff(m):
    _ways(m)
    # Keel and keelson, one below the planking and one over the floors.
    for low,high,w,mat in ((-13.6,-2.6,7,WOOD),(6.8,13,6,FRESH_CUT)):
        m.loft(mat, [[_section(i/12,0)+Vector((0,y,z))
                      for y,z in ((-w,low),(w,low),(w,high),(-w,high))]
                     for i in range(-12,13)])
    for i in range(-5,6):
        _rib(m,i*.2,FRESH_CUT if i in (-1,1,2,3) else WOOD)
    for side in SIDES:
        for j in range(9):
            a,b = sorted((side*(j+.008)/9,side*(j+.992)/9))
            # Through the opening one sees the run of the other planks
            # inside. Leave the new scarf a full frame short of midships.
            end = (1 if j<3 or j==8 or side<0 else (-.2 if j==3 else -.6))
            _strake(m,FRESH_CUT if side>0 and j==3 else WOOD,a,b,end=end)
            for i in range(-4,5):
                if i*.2<=end and (i%2==0 or j in (2,8)):
                    _spike(m,i*.2,(a+b)/2,4.1)
        a,b = sorted((side*.945,side*1.014))
        _strake(m,FRESH_CUT,a,b,inner=-8.6,outer=8.2)
        a,b = sorted((side*.888,side*.928))
        _strake(m,BLUE,a,b,inner=3.1,outer=5.8)
        for i in range(-4,5):
            _spike(m,i*.2,side*.98,8.2,BRASS)
    _transom(m)
    _thwarts(m)
    # Lash two temporary cleats around the fresh sheer rail. All ends
    # stay on the stocks, out of the aisle and clear of the deck.
    for i in (1,3):
        s = i*.2
        a = _section(s,.963,0)
        _timber(m,a+Vector((-17,-2,10)),a+Vector((19,-2,10)),5,7,mat=WOOD)
        for dx in (-9,-4,5,10):
            _binding(m,[a+Vector((dx,y,z)) for y,z in
                        ((-2,13),(-7,11),(-10,-3),(-10,-13),(2,-16),
                         (9,-11),(10,4),(4,12),(-2,13))],1.45,7)
    _binding(m,[_section(.2,.96,7), (65,101,111),(86,105,82),(100,97,61),
                (125,92,65),(151,95,77),_section(.6,.96,7)],1.52)


# Outboard tips of the sail battens, looking from the boat across the yard.
# As the yard lifts, the short luff fans out towards the head.
BATTENS = (
    ((-166,126),(149,102)), ((-169,178),(170,171)), ((-166,239),(178,250)),
    ((-158,301),(170,332)), ((-145,363),(147,414)), ((-130,418),(109,496)),
    ((-110,461),(44,578)),
)
WEFT = (LINEN, SACK, SACK, LINEN, SACK, LINEN)


def _batten(course, u):
    (a,b),(c,d) = BATTENS[course]
    return Vector((a+(c-a)*u,-18-5.5*sin(pi*u),b+(d-b)*u-4*sin(pi*u)))


def _cloth(m, course):
    """A bellied panel sewn around its edges, with both faces and an edge.

    Pull the creases down towards the boom. The line of the battens is
    fixed. Only the sail between them can catch the breeze.
    """
    width,height = 20,8
    surface = WEFT[course]
    def panel(i,j,side):
        u,v = i/width,j/height
        p = _batten(course,u).lerp(_batten(course+1,u),v)
        gust = sin(pi*v)
        belly = gust*(4+sin(pi*u)*(16+.64*course))
        crease = sin(11*pi*u+.8*v+course*.64)+.54*sin(24*pi*u-v)
        p.y += -belly+gust*2.9*crease+side*.49
        return p

    sheets = []
    for side in SIDES:
        grid = [m.points(panel(i,j,side) for i in range(width+1)) for j in range(height+1)]
        # Only the linen carries StreetFabric. The heavier hemp, patch,
        # bolt band and their common seams stay fixed to the battens.
        for j,line in enumerate(grid):
            for i,index in enumerate(line):
                free = surface==LINEN and 2<i<17
                if course==3 and 6<=i<=9 and 2<=j<=6:
                    free = False
                if free and 0<j<height:
                    m.weights[index] = .24*sin(pi*j/height)**2*sin(pi*i/width)
        for j in range(height):
            for i in range(width):
                mat = surface
                # A replacement gore, a blue bolt band and two square
                # patches cut from the same stock as the new luff tape.
                if i==0 or (i==1 and course==0):
                    mat = BLUE
                elif (course,i) in ((4,17),(4,18),(1,4)):
                    mat = LINEN
                elif (course==3 and 6<=i<9 and j in (2,3,4,5)):
                    mat = SEAM
                elif course==5 and i>=17:
                    mat = SACK
                left,top,right,bottom = mat[1]
                poly = [(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
                if side==1:
                    poly.reverse()
                # Turn a full bolt every five strips. Mirror at the seams
                # to keep the coarse weave close to square on the long panels.
                def cloth_uv(x,y):
                    u,v = x/width,y/height
                    if mat==SACK:
                        u = abs((x%10)/5-1)
                        if course%2:
                            u = 1-u
                    elif mat==SEAM:
                        u,v = (x-6)/3,(y-2)/4
                    elif mat==LINEN:
                        u,v = v,abs((x%20)/10-1)
                    return left+(right-left)*u,1-bottom+(bottom-top)*v
                uv = [cloth_uv(x,y) for x,y in poly]
                m.face(mat,[grid[y][x] for x,y in poly],uv)
        sheets.append(grid[0]+[r[-1] for r in grid[1:]]+grid[-1][-2::-1]
                      +[r[0] for r in grid[-2:0:-1]])
    a,b = sheets
    for i in range(len(a)):
        m.face(surface,[a[i],a[i-1],b[i-1],b[i]])


def _spar(m, k):
    r = 4.25 if k in (0,6) else 2.55
    def pole(t):
        p = _batten(k,t)
        p.y -= r-.6
        return p
    m.line(FRESH_CUT if k not in (0,6) else WOOD,
           [pole(-.046)]+[pole(i/20) for i in range(21)]+[pole(1.046)],r,10)
    for end in (-.016,.354,1.016):
        for t in (end-.008,end+.004):
            m.line(CORD,(pole(t-.003),pole(t+.003)),r+.69,10)
    for end in (0,1):
        a = pole(end)
        # A twisted eye through the bolt line, round the bamboo and back.
        for j in (-1,1):
            _binding(m,[a+Vector((j*2.2,-(r+1)*cos(t),r*sin(t)))
                        for t in (i*tau/9 for i in range(10))],1.04,6)


def _rack(m):
    # Heel beams, raking feet and four iron dogs, clear of the cloth.
    m.box(WOOD,(0,11,8),(452,22,16),1.3)
    m.block((0,11,8),(451,22,16))
    for side in SIDES:
        x = side*213
        m.box(WOOD,(x,0,9),(22,148,18),1.5)
        m.block((x,0,9),(22,148,18))
        _timber(m,(x,12,12),(x,12,643),20,20,tip=.74)
        m.block((x,12,327),(18,18,630))
        for hand in SIDES:
            _timber(m,(x,hand*66,17),(x,12,142),11,13,
                    mat=FRESH_CUT if hand<0 else WOOD,across=(1,0,0),tip=.76)
            m.box(IRON,(x,hand*64,17.2),(23,13,4),.56)
        _timber(m,(x,18,470),(x-side*110,18,609),13,10)
        _timber(m,(x,23,18),(x-side*101,23,150),12,10)
        m.block((x,0,76),(13,95,119))
        for z in (27,114,467,597,626):
            m.box(IRON,(x,12,z),(21,21,7),.58)
            m.line(BRASS,[(x,2,z),(x,-.5,z)],1.95,10)
        for h in (80,148):
            m.line(WOOD,[(x,-22,h),(x,12,h)],4.1,10)
            m.line(IRON,[(x,-23,h),(x,-20,h)],5.1,10)
    for z,w,span in ((148,12,446),(611,19,512)):
        _timber(m,(-span/2,13,z),(span/2,13,z),w,w)
        m.block((0,13,z),(span,w,w))
    # A cleated block over each fall, with a pin visible on the lane side.
    for x in (-152,95):
        m.box(WOOD,(x,-2,608),(14,48,15),1.1)
        m.line(IRON,[(x,-35,610),(x,4,610)],4.2)
        m.line(FRESH_CUT,[(x,-31,610),(x,-21,610)],10,16)
        m.line(BRASS,[(x,-36,610),(x,-33,610)],3,10)
        for hand in SIDES:
            m.box(IRON,(x+hand*5,-2,609),(3.4,45,18),.7)
    # The rack is solid across the tensioned plane. The player can reach
    # the low fastening pins from either end of the clear working strip.
    m.block((0,-28,254),(355,33,293))
    m.block((-17,-27,428),(267,30,89))
    m.block((0,-25,488),(155,26,86))


def _lashings(m):
    # Halyards run up the sheaves and turn back around horn cleats. The
    # gathers at the foot tension the sail rather than relying on the cloth.
    for side,x in ((-1,-152),(1,95)):
        corner = _batten(6,0 if side<0 else 1)
        _binding(m,[corner,(x-side*10,-26,610),(x-side*7,-26,618),(x,-26,621),
                    (x+side*7,-26,618),(x+side*10,-26,610),
                    (side*193,-14,320),(side*217,-12,149),
                    (side*216,-12,144),(side*210,-12,144),(side*209,-12,148)],1.73)
        low = _batten(0,0 if side<0 else 1)
        _binding(m,[low,(side*183,-19,83),(side*210,-12,78),
                    (side*215,-12,76),(side*217,-12,80),(side*214,-12,84)],1.85)
        for j in range(3):
            _binding(m,[(side*(213+(14+2*j)*sin(i*tau/20)),-15-1.65*j,
                         111+(42+2*j)*cos(i*tau/20)) for i in range(21)],1.62,7)
        for j in (-3,0,3):
            _binding(m,[(side*(226+j),-24,111),(side*(236+j),-24,111),
                        (side*(236+j),-13,111),(side*(226+j),-13,111),
                        (side*(226+j),-24,111)],1.33,7)
    for u in (0,1):
        _binding(m,[_batten(i,u) for i in range(7)],1.8)
    # Two brails hanging in a mild catenary from the head of each batten.
    for k in (1,3,5):
        a,b = _batten(k,1),_batten(k+1,1)
        _binding(m,[a,a.lerp(b,.3)+Vector((16,1,-10)),
                    a.lerp(b,.5)+Vector((21,3,-6)),
                    a.lerp(b,.8)+Vector((12,2,0)),b],1.1,7)


def sail(m):
    _rack(m)
    for k in range(6):
        _cloth(m,k)
    for k in range(7):
        _spar(m,k)
    _lashings(m)


BUILDERS = {44:skiff, 45:sail}
