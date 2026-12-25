"""The sail gate at CONN_D1_001. Coordinates in cm above the route datum.

The cartway runs along X. Tie the old route socket to the shop side of
the opening. The wider seaward half gives a clear sight of the trade board.
"""
from math import cos, sin, tau

from .net_loft import BRASS, INDIGO, IRON, OCHRE, ROPE


AXIS = 130
POST = 298
HAND = (-1, 1)


def _ring(m, finish, y, profile, n=24):
    def cut(z, r):
        return [(r*cos(tau*i/n), y+r*sin(tau*i/n), z) for i in range(n)]
    m.loft([cut(z,r) for z,r in profile], finish)


def _cheek(m, k, x, y, hand):
    """Carved stone roll at either end of the runner, with a shell boss."""
    z = 68
    m.box(k.BED,(x,y,36),(36,48,33),2)
    m.tube(k.PLAIN,[(x,y+d,z) for d in (-23,-20,20,23)],[16,19,19,16],24)
    for s in HAND:
        m.tube(k.SCROLL,[(x,y+s*d,z) for d in (20,24,25)],[15,13,11],24)
        m.tube(k.PLAIN,[(x,y+s*d,z) for d in (24,26,27)],[8,7.5,6],16)
    m.beam(k.PLAIN,(x,y,69),(hand*19,y,130),(30,23))
    m.beam(k.SCROLL,(x+hand*6,y,69),(hand*28,y,120),(30,7))
    m.block((x,y,52),(33,43,62))
    m.block((hand*26,y,98),(21,34,44))


def _column(m, k, hand):
    """One octagonal stone shoe on each dressed runner. The two grades differ."""
    y = hand*POST
    heel = 6 if hand<0 else 3.5
    run = 126 if hand<0 else 150
    m.box(k.BED,(0,y,(heel+21)/2),(run,72,21-heel),2.1,solid=True)
    m.box(k.PLAIN,(0,y,23),(run-5,66,9),1.5)
    _ring(m,k.PLAIN,y,((22,31),(28,35),(34,35),(39,30),(72,27),(77,29)),8)
    _ring(m,k.SCROLL,y,((66,29),(70,31),(76,30),(79,28)),16)
    _ring(m,k.BED,y,((78,27),(84,27),(87,24)),16)
    m.block((0,y,51),(58,58,71))
    for side in HAND:
        _cheek(m,k,side*(run/2-23),y,side)

    _ring(m,k.WOOD,y,((83,24),(90,25),(118,23),(328,22),
                      (427,22),(466,23),(604,22),(616,24)))
    m.block((0,y,347),(45,45,532))
    for z,r,d in ((95,25,8),(109,24.2,3.5),(381,23,4),
                  (407,23.7,9),(454,24.3,6),(574,23,4)):
        _ring(m,IRON,y,((z-d/2,r),(z+d/2,r)))
        for i in range(8):
            dx,dy = cos(tau*i/8),sin(tau*i/8)
            m.tube(BRASS,[(dx*t,y+dy*t,z) for t in (r-1,r+1.8)],1.6,8)
    for i in range(4):
        _ring(m,ROPE,y,((387+i*3.75,22.2),(389+i*3.75,24.3),(391+i*3.75,22.2)))
    # Long curving knee. The lower tip hugs the column under cart height.
    for s in HAND:
        spine = [(s*14,y,372),(s*32,y,399),(s*46,y,420),(s*57,y,430),(s*76,y,437)]
        m.tube(k.WOOD,spine,[9,10,10,8,7],12)
        m.tube(IRON,[(s*49,y+t,422) for t in (-12,12)],3.7,12)
    m.box(k.WOOD,(0,y,441),(163,37,17),2)
    m.box(k.WOOD,(0,y,454),(107,49,15),1.5)
    m.box(IRON,(0,y,461),(86,56,5),.8)
    m.block((0,y,445),(151,37,25))


def _spray(m,k,hand):
    """Paired haunches under the tie beam. Open scrolls between the ribs."""
    y = hand*POST
    wood = k.WOOD
    for side in HAND:
        def at(u,z):
            return (side*21,y-hand*u,z)

        ribs = [at(17,390),at(42,422),at(74,444),at(104,454),
                at(143,460),at(176,466)]
        m.tube(wood,ribs,[9,10,9,8,7,6],12)
        m.tube(wood,[at(19,404),at(47,434),at(84,462)],[7,6,5],10)
        m.tube(IRON,[(side*x,y-hand*41,422) for x in (11,33)],4.8,12)
        for u,z,r in ((37,449,13),(62,454,9)):
            v = [at(u+r*cos(t),z+r*sin(t)) for t in (tau*i/18 for i in range(19))]
            m.tube(wood,v,3.2,8)
        m.box(wood,(side*22,y-hand*73,466),(21,150,11),1)
        m.tube(BRASS,[(side*x,y-hand*73,466) for x in (26,34)],3.5,12)
    m.box(k.WOOD,(0,y-hand*23,416),(59,21,33),2)
    # The head of the joint closes around the piercing of the post.
    m.box(k.WOOD,(0,y,475),(92,59,29),2)
    for u,z,w,h in ((30,424,34,53),(62,449,42,28),(108,459,60,14)):
        m.block((0,y-hand*u,z),(55,w,h))


def _crest(m,k,y):
    """Three alternating brackets carry the purlins clear of the panel."""
    wood = k.WOOD
    m.box(wood,(0,y,600),(58,51,18),1.7)
    for tier in range(3):
        z = 612+tier*15
        reach = 43+17*tier
        m.box(wood,(0,y,z),(reach*2,21,13),1.3)
        m.box(wood,(0,y,z+5),(22,reach*1.7,13),1.1)
        for sign in HAND:
            m.box(wood,(sign*(reach-9),y,z+6),(19,28,13),1)
            m.box(wood,(0,y+sign*(reach*.85-9),z+8),(33,17,13),1)
            m.box(wood,(sign*(reach-8),y,z+12),(24,30,4))
            m.tube(OCHRE,[(sign*(reach+d),y,z) for d in (-2,2)],3,12)
    for s in HAND:
        m.beam(wood,(s*12,y,602),(s*77,y,645),(16,13))
    m.block((0,y,624),(132,68,51))


def _frame(m,k):
    wood = k.WOOD
    for side in HAND:
        _column(m,k,side)
        _spray(m,k,side)
    # A pair of through beams with alternating iron straps and wedged ends.
    for z in (482,590):
        m.box(wood,(0,0,z),(63,736,32),2.3,solid=True)
        for hand in HAND:
            for v in (319,354):
                m.box(IRON,(0,hand*v,z),(66,6,35),.8)
                for side in HAND:
                    m.tube(BRASS,[(side*x,hand*v,z) for x in (31,35)],2.1,8)
            m.box(wood,(0,hand*339,z),(78,13,41),1.4)
            m.box(k.COPING,(0,hand*367,z),(55,6,21),1.2)
    for y in (-POST,-165,0,165,POST):
        _crest(m,k,y)
    # Deep openings in the flanking lights show the sky through the arch.
    for hand in HAND:
        for v in (174,275):
            m.box(wood,(0,hand*v,536),(38,17,85),1.1)
        for s in HAND:
            with m.frame((s*14,hand*224,536),0):
                for a,b in (((-42,0),(0,33)),((0,33),(42,0)),
                            ((42,0),(0,-33)),((0,-33),(-42,0))):
                    m.beam(wood,(0,*a),(0,*b),7)
                for u in (-31,0,31):
                    m.box(wood,(0,u,0),(6,5,80))
                m.box(wood,(0,0,0),(6,83,5))
                for u in (-21,21):
                    m.box(wood,(0,u,0),(12,12,12),1)
                    m.tube(BRASS,[(s*x,u,0) for x in (5,8)],3.2,10)
        m.block((0,hand*226,536),(36,111,88))
    for x in HAND:
        m.box(wood,(x*50,0,616),(17,649,17),1)
    m.box(wood,(0,0,621),(21,770,24),1.2)


def _sun_and_sails(m, k):
    """Raised inlay on an indigo sign. Port and starboard have matching reliefs."""
    def cut(finish, shape, high):
        area = sum(y*v-z*u for (y,z),(u,v) in zip(shape,shape[1:]+shape[:1]))
        if area<0:
            shape = shape[::-1]
        m.loft([[(x,y,z) for y,z in shape] for x in (42,high)],finish)

    def line(finish, coords, r, x=45):
        m.tube(finish,[(x,y,z) for y,z in coords],r,8)

    # The outer fan is the setting sun, the inner planks catch the light.
    m.tube(OCHRE,[(x,-91,20) for x in (42,45)],19,36)
    m.tube(BRASS,[(x,-91,20) for x in (44,46)],15.8,36)
    for i in range(13):
        a = tau*i/13
        line(BRASS,[(-91+r*cos(a),20+r*sin(a)) for r in (22,26)],1.2,43)
    for dy,dz,scale in ((-119,2,.7),(-59,40,.63),(94,26,1)):
        line(k.LIME,[(dy+u*scale,dz+v*scale) for u,v in
                     ((-15,1),(-7,1),(0,-4),(6,3),(13,6))],1.35,43)

    # Concave sheer, kicked bow, rudder and a pair of battened sails.
    cut(BRASS,[(-81,-8),(-62,-14),(-42,-18),(23,-18),(59,-12),
               (82,-1),(66,-24),(41,-33),(-50,-33),(-72,-24)],46)
    line(IRON,[(-69,-18),(-52,-24),(37,-24),(66,-17)],1.7,46.3)
    for y in (-50,-40,-30,-20,-10,0,10,20,30,40):
        m.tube(OCHRE,[(x,y,-28) for x in (45,47)],1.6,8)
    line(BRASS,[(-62,-15),(-71,-32)],2,44)
    line(BRASS,[(-63,-8),(-36,24),(-3,-18)],1.15,43.5)
    line(BRASS,[(63,-11),(15,46),(-11,-18)],1.05,43.5)
    for y,w,tip,base,n in ((-34,36,25,-12,4),(15,55,45,-12,6)):
        # Separate planks and slightly bowed battens throw real shadows.
        levels = []
        for j in range(n+1):
            t = j/n
            z = base+(tip-base)*t
            start = y-w*(.33-.12*t)
            end = y+w*(.57+.20*sin(t*2.9)-.19*t)
            levels.append(((start,z),(end,z-10*t)))
        for (a,b),(c,d) in zip(levels,levels[1:]):
            cut(k.LIME,[a,b,d,c],46)
        for a,b in levels:
            line(OCHRE,[a,b],1.2,46.5)
        line(BRASS,[(y,-20),(y,tip+2)],1.75,46.4)
        line(BRASS,[(y,tip),(y-12,tip-1),(y-23,tip+2)],1.65,44)
    # Curl the ends of the waves back toward the approaching boat.
    for j in (-1,1):
        for i in range(3):
            y = (83+21*i)*j
            z = -29+2*i
            line(BRASS,[(y+j*a,z+b) for a,b in ((-13,-8),(-4,-6),(7,3),
                  (7,10),(3,13),(-4,11),(-4,6),(0,5))],1.7,43.8)
    for j in range(2):
        line(BRASS,[(v,-38-6*j+2*sin(v*.14+j*.9)) for v in range(-134,135,3)],1.32,43.6)


def _panel(m,k):
    # Peg through the timber, past the two indigo faces, into the through beam.
    m.box(k.WOOD,(0,0,538),(78,330,142),2,solid=True)
    for s in HAND:
        with m.frame((0,0,538),180 if s<0 else 0):
            m.box(INDIGO,(40,0,0),(7,315,125),1.3)
            for hand in HAND:
                m.box(k.WOOD,(41,0,hand*65),(13,347,12),1.1)
                m.box(k.WOOD,(41,hand*162,0),(15,18,132),1.5)
                m.box(BRASS,(46,0,hand*58),(3,312,3),.4)
                m.box(BRASS,(46,hand*152,0),(3,3,116),.4)
                for d in HAND:
                    y,z = hand*152,d*58
                    m.box(OCHRE,(47,y,z),(3,15,15),.6)
                    m.tube(IRON,[(u,y,z) for u in (48,50)],3,12)
                    m.box(BRASS,(44,hand*142,d*47),(3,18,3),.4)
                    m.box(BRASS,(44,hand*132,d*52),(3,3,11),.4)
            _sun_and_sails(m,k)


def _bell(m, k):
    """The departure bell faces the weighing tables. Braided pull below."""
    # The housing is on the outer face, away from carts and the two shop doors.
    y = POST
    m.box(k.WOOD,(0,y+47,324),(25,112,18),1.4,solid=True)
    m.beam(k.WOOD,(0,y,247),(0,y+74,324),(14,17),solid=True)
    for h in (279,315,332):
        _ring(m,IRON,y,((h,23.8),(h+5,23.8)))
    for d in (74,86,98):
        m.box(IRON,(0,y+d,324),(27,5,20),.65)
    y += 80
    m.tube(IRON,[(0,y,321),(0,y,282)],3.6,12)
    for hand in HAND:
        m.tube(BRASS,[(0,y,305),(hand*7,y,305),(hand*11,y,299),
                      (hand*9,y,291),(0,y,285)],2.6,10)
    # Hollow casting. Turn up the inner lip under the sound bow.
    profile = ((0,288),(12,287),(18,282),(19,274),(21,253),(25,243),
               (28,241),(28,237),(24,237),(20,244),(17,254),(15,276),(11,280),(0,281))
    rings = [m.points((r*cos(tau*i/32),y+r*sin(tau*i/32),z) for i in range(32))
             for r,z in profile[1:-1]]
    m.face(rings[0],BRASS)
    for a,b in zip(rings,rings[1:]):
        for j in range(32):
            m.face([a[j],a[j-1],b[j-1],b[j]],BRASS)
    m.face(rings[-1][::-1],BRASS)
    for z,r in ((276,19.6),(255,21.8),(245,24.8)):
        _ring(m,BRASS,y,((z-1,r-.6),(z,r+.6),(z+1,r-.6)))
    for i in range(12):
        s,c = sin(tau*i/12),cos(tau*i/12)
        m.tube(BRASS,[(r*c,y+r*s,264) for r in (18,22)],2.1,8)
    m.tube(IRON,[(0,y,z) for z in (284,241,237,228,224)],[3,3,6,7,3],16)
    m.block((0,y,259),(43,43,61))
    # Attached hemp pull, with a real bight and two whipping bands.
    m.tube(ROPE,[(0,y,226),(0,y,208),(-3,y-4,188),(-5,y-8,177),
                 (-5,y-17,166),(0,y-24,158),(5,y-17,166),(5,y-8,177),
                 (1,y-4,190),(1,y-2,201)],1.65,8)
    m.tube(ROPE,[(0,y-4,187),(0,y-4,194)],4.7,12)


def _roof(m,k):
    # Use the same swept tile bed as the older harbour gates. The purlins
    # reach through all five brackets and turn up at the end rafters.
    for side in HAND:
        m.tube(k.WOOD,[(side*72,y,652+21*(y/407)**6) for y in k.series(-399,399,24)],10,12)
        for y in (-POST,-165,0,165,POST):
            m.beam(k.WOOD,(side*78,y,654),(0,y,743),14)
        m.box(k.WOOD,(side*97,0,638),(26,704,14),1.4)
        for y in (-POST,-165,0,165,POST):
            m.box(k.WOOD,(side*84,y,642),(36,19,15),1.1)
        end = side*383
        m.loft([[(x,end+dy,z) for x,z in ((-88,641),(0,749),(88,641))]
                for dy in (-7,7)],k.LIME)
        m.box(k.WOOD,(0,end,647),(189,22,19),1)
        m.box(k.WOOD,(0,end,694),(14,23,112),1)
        for s in HAND:
            m.beam(k.WOOD,(s*90,end,644),(0,end,749),14)
        _ring(m,k.TILE,side*388,((764,9),(777,13),(782,13),(793,7),(800,8),(806,2)),16)
    m.box(k.WOOD,(0,0,685),(19,773,110),1)
    k.roof(m,814,215,654,789,across=True)


def build(m, k):
    with m.frame((0,AXIS,0),0):
        _frame(m,k)
        _panel(m,k)
        _bell(m,k)
        _roof(m,k)
    m.eye = ((-1280,45,168),(0,130,424))
    m.inside = ((285,134,168),(0,130,545))
