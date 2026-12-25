"""Five open bays at the east side of South Shipyard square.

Local X points down Rib Walk, -Y faces the water. The two eaves run
parallel to the street. Heights are cm above the centre of the paving.
"""

from math import cos, sin, tau

from . import drying_roof

BENTS = (-750, -450, -155, 155, 450, 750)
# Survey the two rows independently. Each octagonal shoe bites the
# actual flagged bed by 1-2 mm even where the last bay falls away.
HEELS = ((-1., -.2, -.2, -.2, -.2, -1.), (-.2, .55, 1.35, 1.35, 1.35, 1.35))
IRON = ('StreetDressingClamp', (.781, .795, .953, .968))
OCHRE = ('TradeClamp', (.793, .082, .936, .178))
REED = ('TradeClamp', (.015, .835, .239, .914))
INDIGO = ('StreetDressingClamp', (.043, .022, .210, .176))
ROPE = ('StreetDressingClamp', (.514, .519, .735, .728))
BRASS = ('StreetDressingClamp', (.543, .788, .728, .951))


def _foot(m, k, x, y, heel):
    def ring(stone, profile, sides):
        def cut(z, r):
            return [(x+r*cos(tau*(i+.5)/sides), y+r*sin(tau*(i+.5)/sides), z)
                    for i in range(sides)]
        m.loft([cut(z,r) for z,r in profile], stone)

    ring(k.BED, ((heel,34),(11,34),(14,31)), 8)
    ring(k.PLAIN, ((13,30),(17,30),(21,25),(37,23),(40,25),(43,23)), 12)
    ring(k.SCROLL, ((35,24),(36,25),(38,25)), 12)
    # The turned shoulders and double iron binding interrupt the long grain.
    ring(k.WOOD, ((42,19),(50,18.5),(92,17),(286,16.5),(385,16),(399,18)), 16)
    for z, r, d in ((49,19,6),(62,18.7,2.5),(355,16.92,3),(386,17.6,8)):
        ring(IRON, ((z-d/2,r),(z+d/2,r)), 16)
    for side in k.SIDES:
        m.tube(BRASS, [(x,y+side*16,386),(x,y+side*18.7,386)], 2.3, 8)
    m.block((x,y,(16+heel)/2), (61,61,16-heel))
    m.block((x,y,29), (45,45,28))
    m.block((x,y,222), (33,33,360))


def _arms(m, k, x, y, side):
    """Three alternating bearing courses, outer arms beneath the fascia."""
    wood = k.WOOD
    m.box(wood,(x,y,399),(41,41,16),1.5)
    for xsign in k.SIDES:
        m.beam(wood,(x+xsign*8,y,340),(x+xsign*77,y,399),(14,15))
        m.box(wood,(x+xsign*62,y,398),(49,19,10),1.1)
        m.tube(IRON,[(x+xsign*63,y-12,391),(x+xsign*63,y+12,391)],2.8,10)
    m.box(wood,(x,y,413),(123,21,15),1.35)
    m.box(wood,(x,y+side*13,426),(19,154,15),1.35)
    for dx in (-47,47):
        m.box(wood,(x+dx,y,426),(22,32,14))
    for dy in (-44,72):
        m.box(wood,(x,y+dy*side,438),(29,24,14),.85)
    m.box(wood,(x,y+side*73,448),(86,17,12),1)
    # The upper piercing is visible from the arcade at either end.
    m.beam(wood,(x,y-side*3,365),(x,y-side*92,453), (17,16))
    m.tube(BRASS,[(x-12,y-60*side,421),(x+12,y-60*side,421)],2.8,10)


def _frame(m, k):
    wood = k.WOOD
    for j, side in enumerate(k.SIDES):
        y = 350*side
        for x, heel in zip(BENTS, HEELS[j], strict=True):
            _foot(m,k,x,y,heel)
            _arms(m,k,x,y,side)
        # Through tenons finish proud of the last post.
        m.box(wood,(0,y,412),(1600,25,22),2,solid=True)
        m.box(wood,(0,side*418,457),(1570,18,19),1.4)
        m.box(wood,(0,y,468),(1517,19,27),1.4)
        m.box(wood,(0,y+side*13,414),(1568,4,6))
        for x in BENTS:
            m.box(wood,(x,y,485),(43,29,13),1)
    for x in BENTS:
        m.box(wood,(x,0,450),(24,857,28),1.7,solid=True)
        # The outer pair carry the hip, the middle four take the light well.
        if abs(x) == 750:
            m.box(wood,(x,0,479),(24,559,33),1.35)
            for side in k.SIDES:
                m.beam(wood,(x,side*255,457),(x,side*159,490),14)
            continue
        m.box(wood,(x,0,591),(22,413,22),1.3)
        for side in k.SIDES:
            y = side*146
            m.box(wood,(x,y,583),(20,21,248),1.3,solid=True)
            m.beam(wood,(x,side*301,459),(x,y,584),(20,21))
            m.beam(wood,(x,side*26,461),(x,y,548),(12,16))
            m.box(wood,(x,y,605),(35,31,15),1.5)
            m.box(wood,(x,y,693),(59,40,17),1.3)
            m.beam(wood,(x,y,657),(x,side*218,716),(12,14))
            m.beam(wood,(x,y,704),(x,side*48,796),(15,16))
        m.box(wood,(x,0,710),(19,442,19),1.5)
        m.box(wood,(x,0,765),(16,17,100),1.3)
        m.box(wood,(x,0,795),(19,122,17),.9)


def _loft(m, k):
    """Slatted wind vents catch light above a pendent white plaster apron."""
    wood = k.WOOD
    for side in k.SIDES:
        y = 146*side
        m.box(wood,(0,y,612),(1116,27,26),1.45)
        m.box(wood,(0,y,634),(1101,18,16),.95)
        m.box(wood,(0,y,694),(1134,21,15),1.25)
        m.box(wood,(0,y,721),(1166,18,16),1.2)
        for left,right in zip((-541,*BENTS[1:-1]),(*BENTS[1:-1],541)):
            count = round((right-left)/24)
            for n in range(count):
                x = left+(right-left)*(n+.5)/count
                m.box(wood,(x,y,664),(4,10,52))
            for z in (649,680):
                m.box(wood,((left+right)/2,y+side*5,z),(right-left,7,4))
        for x in (-541,541):
            m.box(wood,(x,y,663),(15,17,125),1.2)
    m.box(wood,(0,0,815),(1094,23,24),1.7)
    for s in k.SIDES:
        with m.frame((s*540,0,0),90*s):
            for z in (613,632,695,717):
                m.box(wood,(0,0,z),(319,24,18),1.1)
            for hand in k.SIDES:
                m.box(k.LIME,(hand*108,0,663),(68,12,53),1)
                m.box(wood,(hand*71,0,665),(10,19,62),.9)
                m.beam(wood,(hand*163,0,717),(hand*7,0,815),(16,17))
                m.beam(wood,(0,0,701),(hand*63,0,765),(11,13))
                m.beam(wood,(0,0,712),(hand*33,0,808),(10,14))
            for n in range(-4,5):
                m.box(wood,(n*14,0,663),(4.5,12,57))
            m.box(wood,(0,0,663),(149,10,5))
            m.box(wood,(0,0,767),(14,21,106),1)


def _pendants(m, k):
    from .loft_sites import LAMPS

    for x,y,soffit,_ in LAMPS:
        if soffit == 436:
            continue
        # Socket in a pegged tenon, double stirrup, sliding brass collars.
        m.box(k.WOOD,(x,y,437),(23,31,13),1)
        m.box(IRON,(x,y,431),(17,27,7),1)
        for s in k.SIDES:
            m.tube(IRON,[(x,y+s*10,434),(x,y+s*10,386),(x,y+s*12,soffit+23),
                         (x,y+s*7,soffit+5)],1.25,8)
        for z in (soffit+19,392,425):
            m.box(BRASS,(x,y,z),(4,26,3.5),.45)
        m.box(k.WOOD,(x,y,soffit+4),(15,26,8),.9)
        m.box(BRASS,(x,y,soffit+7),(16,27,3),.5)


def _fish(m, hand):
    """A shallow relief cut into the blue sign. The back meets the inset panel."""
    def world(x,y,z):
        return (hand*(x-58),y,z)

    def line(mat,path,radius,sides):
        m.tube(mat,[world(*p) for p in path],radius,sides)

    def contour(outline, mat, depth):
        # Sections normal to the fish's spine. The centre pair of edges
        # forms a convex highlight, the top and bottom cut back to the face.
        def section(x,b,t):
            return [world(x,y,z) for y,z in ((-7,b),(-7,t),(-10,t),
                                         (depth+.6,t-1.2),(depth,b+1.2),(-10,b))]
        m.loft([section(x,b,t) for x,b,t in outline[::hand]],mat)

    contour(((-44,-4,7),(-28,-2,4),(-10,-9,10),(9,-13,13),
             (26,-10,11),(36,-6,8),(42,-1,4)),BRASS,-13)
    for s in (-1,1):
        contour(((-49,14*s-2,14*s+2),(-40,6*s-5,6*s+6),(-29,-1,4)),BRASS,-12)
    contour(((-18,6,10),(-3,8,18),(10,7,15),(19,6,10)),OCHRE,-11.5)
    contour(((-2,-14,-9),(8,-18,-9),(19,-12,-7)),OCHRE,-11.5)
    line(IRON,[(31,-11,4),(31,-14,4)],2.7,12)
    line(BRASS,[(31,-13,4),(31,-14.6,4)],1.15,8)
    line(OCHRE,[(23,-12,10),(19,-13,6),(18,-13.6,0),
                  (20,-13.5,-6),(24,-12,-9)],1.1,6)
    for x in (-9,1,11):
        line(OCHRE,[(x,-12.1,7),(x-4,-13.3,2),(x,-12.85,-5)],1.05,6)


def _guild_mark(m, k):
    """Two inward-facing fish bracket the approach from either end of Rib Walk."""
    for end in k.SIDES:
        with m.frame((854*end,0,406),90*end):
            # Carry the sign out beneath the drip edge so the relief gets
            # open sky. The two returns tenon back into the last girder.
            for x in (-84,84):
                m.box(k.WOOD,(x,54,40),(14,117,13),1)
                m.beam(k.WOOD,(x,15,36),(x,92,64),10)
                m.box(IRON,(x,5,40),(15,8,14),.5)
                m.tube(BRASS,[(x,0,40),(x,-6,40)],2,8)
                m.box(IRON,(x,0,32),(6,12,23),.5)
                m.box(BRASS,(x,0,30),(10,15,4))
            m.box(k.WOOD,(0,0,0),(249,14,61),2,solid=True)
            m.box(INDIGO,(0,-7.2,0),(230,3,49),.5)
            for side in k.SIDES:
                m.box(k.WOOD,(0,-8,side*26),(250,7,6),.9)
                m.box(BRASS,(0,-11,side*26),(233,2,1.4))
                m.box(k.WOOD,(side*116,-8,0),(6,7,49),.8)
                for z in (-19,19):
                    m.tube(BRASS,[(side*116,-9,z),(side*116,-13,z)],2.15,8)
                _fish(m,-side)
            for s in k.SIDES:
                m.beam(BRASS,(0,-9,-14),(s*9,-9,0),2.5)
                m.beam(BRASS,(s*9,-9,0),(0,-9,14),2.5)
            m.tube(OCHRE,[(0,-8,0),(0,-13,0)],5,8)


def _blinds(m, k):
    """Split cane, reefed high on the sea side to let the breeze through."""
    for x,side,n in ((-302,-1,8),(302,-1,3),(-302,1,18)):
        with m.frame((x,side*381,0),0 if side<0 else 180):
            for s in k.SIDES:
                m.box(k.WOOD,(s*97,7,406),(10,49,9),.8)
                m.tube(IRON,[(s*97,-18,406),(s*97,-10,406)],3,10)
            m.tube(k.WOOD,[(-136,0,401),(136,0,401)],5,12)
            for i in range(n):
                # Fine slots between reeds. Three cross ties carry every strip.
                mat = INDIGO if i in (2,n-3) else REED
                m.box(mat,(0,0,394-5*i),(242,2.8,4.6))
            z = 398-5*n
            m.tube(k.WOOD,[(-137,0,z),(137,0,z)],4.4,10)
            m.tube(REED,[(-122,0,z),(122,0,z)],10,18)
            for pos in (-115,-82,0,82,115):
                m.tube(ROPE,[(pos,-1,405),(pos,-1,z)],1.2,6)
                m.tube(INDIGO,[(pos-2,0,z),(pos+2,0,z)],10.55,18)
                if abs(pos)!=82:
                    continue
                m.tube(ROPE,[(pos,1,404),(pos,2,z+18),(pos,8,z+9),
                             (pos,11,z),(pos,8,z-9),(pos,0,z-11.1),
                             (pos,-8,z-9),(pos,-11,z),(pos,-8,z+9),
                             (pos,-2,z+17),(pos,-2,404)],1.25,7)
                m.tube(ROPE,[(pos,-5,z+11),(pos+3,-16,z-10),(pos,-17,z-26)],
                       (1.1,1.2,2.4),7)
            m.block((0,0,(z+390)/2),(242,7,410-z))


def drying_hall(m, kit):
    _frame(m,kit)
    _loft(m,kit)
    _pendants(m,kit)
    _guild_mark(m,kit)
    _blinds(m,kit)
    drying_roof.build(m,kit)
    m.eye = ((-1300,-1960,320), (0,0,325))
    m.inside = ((-632,21,165), (170,211,335))
