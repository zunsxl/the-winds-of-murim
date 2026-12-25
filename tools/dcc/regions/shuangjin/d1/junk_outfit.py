"""Deck loads of D1's four trades, from cut sailcloth to spar timber.

All lashings and blocks here travel with the hull. Leave the moving
mooring lines to MurimBerthActor. The gaps in the handrails are for
those lines and give an unobstructed view of the load from the pier.
"""
from math import cos, sin, tau

from build_shuangjin_vessels import BUNDLE, CORD, SACK, spiral, windlass
from build_shuangjin_world_infra import SIDES, WOOD, cell
from .junk_hulls import BLACK, CEDAR, GOLD, INDIGO, PINE, SLATE, TEAK, VERMILION, colours
from .junk_rigs import BAST, REED

COTTON = cell('TradeClamp',1,2)
FELT = cell('TradeClamp',3,3)


def _returns(h):
    """Two short post-and-rail runs on each quarter with belaying pins."""
    m = h.m
    paint,_,edge = colours(h)
    for side in SIDES:
        for end in SIDES:
            # The foremast has its own supports. Stop the rails before
            # the two fairleads instead of closing the decks at the ends.
            a,b = (.27,.551) if end>0 else (.306,.579)
            points = []
            for j in range(7):
                t = end*(a+(b-a)*j/6)
                x,y,z = t*h.half,side*h.breadth(t)*.888,h.rail(t)
                top = z+(62 if h.n==2 else 49)
                points.append((x,y,top))
                if j%2:continue
                m.box(TEAK,(x,y,z+14),(8.5,9.5,(top-z-14)*2+6),.82)
                if j in (0,6):
                    m.box(edge,(x,y,top+6),(11,12,7),1.14)
                    m.tube(GOLD,[(x,y,top+7),(x,y,top+12)],3.3,7)
            m.tube(TEAK,points,5.4,9)
            m.tube(paint,[(x,y,z-22) for x,y,z in points],3.2,8)
            # A narrow collision strip follows the inside of the bulwark.
            m.beam(TEAK,(points[0][0],points[0][1],points[0][2]-38),
                   (x,y,top-38),7.9,solid=True)


def _parcel(m,p,size,mat,seal):
    """Two turns of rope and a dyed centre band through the body of the bale."""
    x,y,z = p
    w,d,h = size
    m.box(mat,(x,y,z+h/2),(w,d,h),min(w,d,h)*.151,solid=True)
    for side in SIDES:
        a = x+side*w*.273
        m.box(BAST,(a,y,z+h/2+.6),(4.5,d+1.8,h+1.2),.77)
    m.box(seal,(x,y,z+h/2+.65),(w+1.4,6,h+1.4),1.2)
    for side in SIDES:
        m.box(seal,(x,y+side*d/2,z+h*.66),(w*.362,2.1,h*.206),.84)
        m.box(GOLD,(x,y+side*(d/2+1),z+h*.66),(6,1.8,5))


def _case(m,x,y,z,w,d,h,finish):
    m.box(finish,(x,y,z+h/2),(w,d,h),2.1,solid=True)
    for dz in (4,h-6):
        m.box(TEAK,(x,y,z+dz),(w+3,d+2.5,8),.87)
    for side in SIDES:
        for corner in SIDES:
            m.box(TEAK,(x+side*(w/2-4),y+corner*(d/2-4),z+h/2),(10,10,h),1)
        m.box(BLACK,(x+side*w*.318,y,z+.5*h+.8),(5.1,d+5,h+1.6),.64)
        m.box(GOLD,(x,y+side*(d/2+2),z+h-11),(10,3.2,16),.65)
        m.tube(BLACK,[(x,y+side*d/2,z+h-11),(x,y+side*(d/2+6),z+h-11)],2.51,8)


def _oil(m,x,y,z,r,height):
    levels = [(0,.85),(.06,.88),(.25,.957),(.554,1),(.833,.943),(1,.85)]
    m.tube(PINE,[(x,y,z+height*v) for v,_ in levels],[r*b for _,b in levels],16)
    for cut,rad in ((.079,.91),(.314,.999),(.702,1.016),(.917,.937)):
        m.tube(BLACK,[(x,y,z+height*cut-3),(x,y,z+height*cut+3)],r*rad,16)
    for j in range(9):
        t = j*tau/9
        path = [(x+cos(t)*r*b*.998,y+sin(t)*r*b*.998,z+v*height) for v,b in levels]
        m.tube(TEAK,path,1.16,5)
    m.tube(CEDAR,[(x+r*.42,y,z+height-1),(x+r*.42,y,z+height+3.5)],r*.131,9)
    m.block((x,y,z+height/2),(1.76*r,1.76*r,height))


def _transfer(h):
    """BRTH_001. Leave a clear corner to take the parcel off the crane."""
    m,z = h.m,h.deck+1
    windlass(h)
    for y in (-68,74):
        for j in range(2):
            side = y>0
            cover = (COTTON,SLATE) if side else (SACK,BUNDLE)
            _parcel(m,(126+106*j,y,z),(100,91,75),cover[j],INDIGO if side else VERMILION)
    _parcel(m,(126,-68,z+76.1),(92,85,62),SACK,INDIGO)
    _case(m,125,73,z+76.1,91,81,59,CEDAR)
    _oil(m,44,-70,z,24,68)
    spiral(m,43,101,z+1.98,26,4)
    # The returning line has just been loosened and led between the mast and the load.
    m.tube(CORD,[(65,118,z+2.3),(55,134,z+2.3),(39,139,z+2.4),
                 (14,126,z+2.1),(2,103,z+2.2),(6,87,z+2.15)],2.35,8)


def _bales(h):
    """BRTH_002. A covered consignment and the last two jars still exposed."""
    m,z = h.m,h.deck+1
    for side in SIDES:
        for j in range(3):
            _parcel(m,(111+j*93,side*65,z),(87,99,66),
                    (FELT,COTTON,SACK)[j],INDIGO)
        for j in (0,1):
            _parcel(m,(146+j*93,side*65,z+67.14),(85,96,55),COTTON,VERMILION)
    # An oilskin over the two tiers, weighted along the projecting skirts.
    # The inside and outside of each corner turn together, including
    # the two steeply hanging ends of the cover.
    profile = ((-120,55,-121.8,55),(-124,115,-125.9,115.6),
               (-116,125,-116.6,126.8),(-48,125,-48,126.8),
               (-16,125,-16,126.8),(0,123,0,124.8),(16,125,16,126.8),
               (111,125,111.9,126.8),(123,113,124.9,113.7),(125,72,126.8,72))
    for j in range(4):
        x0,x1 = 89+j*50,89+(j+1)*50
        rings = [[(x0,y,z+base),(x0,u,z+top),(x1,u,z+top),(x1,y,z+base)]
                 for y,base,u,top in profile]
        m.loft(rings,INDIGO if j in (0,3) else REED)
    for x in (106,189,271):
        m.tube(CORD,[(x,y,z+d) for y,d in [(-112,3),(-130,109),(-122,126),
                                           (-108,129),(109,129),(125,125),
                                           (131,110),(113,4)]],2.6,8)
        for sign in SIDES:
            m.box(TEAK,(x,sign*118,z+6),(19,14,12),1)
    for sign in SIDES:
        _oil(m,378,sign*48,z,30,87)


def _outgoing(h):
    """BRTH_003. Sealed chests and a pair of sailcloth bales by the foremast."""
    m,z = h.m,h.deck+1
    for s in SIDES:
        for i in range(2):
            _case(m,134+i*126,s*73,z,115,86,79,SLATE if i else CEDAR)
        _parcel(m,(162,s*73,z+80.6),(117,84,64),SACK if s>0 else COTTON,VERMILION)
    _oil(m,333,0,z,33,79)
    spiral(m,-76,-85,z+2.35,32,3)


def _poles(h):
    """BRTH_004. Standing timber on the two saddles, with sailcloth alongside."""
    m,z = h.m,h.deck+1
    for i in (0,1):
        x = 104+207*i
        m.box(TEAK,(x,-53,z+7),(28,154,14),1.2)
        for y in (-121,15):
            m.box(TEAK,(x,y,z+40),(21,15,81),1.15)
    stack = ((-88,29.4,16),(-53,32.5,19),(-16,30.45,17),
             (-72,58,18),(-34,59.2,18),(-53,85.4,16.4))
    for i,(y,d,r) in enumerate(stack):
        a,b = 67+8*(i%3),369-11*(i%2)
        mat = (WOOD,TEAK,PINE)[i%3]
        m.tube(mat,[(a,y,z+d),(b,y,z+d)],r,12,cap=CEDAR)
        for sign,x in ((-1,a),(1,b)):
            m.tube(VERMILION if i in (1,3) else TEAK,
                   [(x-sign*3,y,z+d),(x+sign*1.2,y,z+d)],r*.32,10)
    for x in (135,284):
        for k in (-3,3):
            m.tube(CORD,[(x+k,y,z+d) for y,d in ((-96,14),(-106,30),(-90,66),
                  (-62,102),(-44,102),(-14,69),(3,31),(-4,14),(-96,14))],2.8,7)
    m.block((214,-51,z+53),(290,130,103))
    for i in range(2):
        _parcel(m,(128+113*i,81,z),(102,86,82),SACK,INDIGO)
    _oil(m,330,75,z,26,71)


def stow(h):
    _returns(h)
    (_transfer,_bales,_outgoing,_poles)[h.n-1](h)
