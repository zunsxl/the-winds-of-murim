"""Open quarter galleries and the low, covered after holds of D1 junks."""

from build_shuangjin_vessels import BAMBOO, CORD
from build_shuangjin_world_infra import SIDES, WOOD
from .junk_hulls import BLACK, CEDAR, GOLD, INDIGO, IVORY, PINE, TEAK, VERMILION, colours
from .junk_rigs import BAST


def _screens(h,side,left,right,y,deck,eaves,paint,arched):
    """Woven screens and sliding shutters leave the central opening clear."""
    m = h.m
    bays = 4 if arched else 3
    spacing = (right-left)/bays
    sill,head = deck+59,eaves-15
    for i in range(bays+1):
        x = left+i*spacing
        m.box(TEAK,(x,y,(deck+eaves)/2),(10,11,eaves-deck+6),1.25)
        m.box(paint,(x,y,eaves-7),(16,14,9),1.15)
        m.box(GOLD,(x,y,sill-8),(11,12,5),.6)
        if i==bays:
            continue
        mid = x+.5*spacing
        m.box(PINE,(mid,y,(sill+deck)/2),(spacing-6,6,sill-deck),1.25)
        m.box(paint,(mid,y+side*3.2,sill-19),(spacing-17,4,22),1)
        m.box(GOLD,(mid,y+side*5.2,sill-19),(9,2.2,6))
        if i in (0,bays-1):
            if arched:
                m.box(BAMBOO,(mid,y,(sill+head)/2),(spacing-6,4,head-sill))
                for j in range(1,4):
                    m.box(TEAK,(x+j*spacing/4,y+side*3,(sill+head)/2),
                          (2.4,3.4,head-sill+2))
            else:
                # A light silk shutter with a fretwork lozenge and four spurs.
                m.box(IVORY,(mid,y,(sill+head)/2),(spacing-6,3,head-sill))
                yh = y+side*3.1
                zm = (sill+head)/2
                for dx in SIDES:
                    for dz in SIDES:
                        a = (mid+dx*spacing*.323,yh,zm)
                        b = (mid,yh,zm+dz*(head-sill)*.35)
                        m.beam(TEAK,a,b,3.2)
                        m.beam(TEAK,b,(mid+dx*spacing*.35,yh,b[2]),3.2)
                    m.box(TEAK,(a[0],yh,zm),(3.4,4.1,head-sill))
        elif arched:
            # A lashed blind pulled up from the clear side of the hold.
            z = head-9 if side==1 else head-26
            m.box(BAMBOO,(mid,y,(head+z)/2),(spacing-4,3.5,head-z+2))
            m.tube(BAMBOO,[(x+3,y,z),(x+spacing-3,y,z)],7.3,10)
            for s in SIDES:
                u = mid+spacing*.27*s
                m.tube(BAST,[(u-2,y,z),(u+2,y,z)],7.88,9)
    for z,mat,depth,size in ((deck+6,TEAK,12,13),(sill,TEAK,13,8),
                              (head,paint,10,7),(eaves-1,TEAK,15,14)):
        m.box(mat,((left+right)/2,y,z),(right-left+20,depth,size),1)
    m.block(((left+right)/2,y,(deck+eaves)/2),(right-left,10,eaves-deck))


def _crown(h,left,right,half,eaves,paint,arched):
    """The split bamboo covering turns down over the edge battens."""
    m = h.m
    span = right-left+28
    mid = (left+right)/2
    rise = 55 if arched else 39
    bays = 4 if arched else 3
    def p(q,t,d=0):
        u,v = 2*q-1,2*t-1
        lift = (1-v*v if arched else (1-abs(v))**1.48)*rise
        return (mid+span*u*.5,half*1.16*v,eaves+4+lift+(8 if arched else 15)*u**4+d)
    for j in range(bays):
        a,b = j/bays,(j+1)/bays
        # Transverse hoops, then the woven sheet a hand above the head beam.
        rings = [[p(a,i/16,0),p(a,i/16,4.6),p(b,i/16,4.6),p(b,i/16,0)]
                 for i in range(17)]
        m.loft(rings,BAMBOO if arched else INDIGO)
    for j in range(bays+1):
        m.tube(TEAK,[p(j/bays,i/16,3) for i in range(17)],5.5 if j in (0,bays) else 3.7,8)
    for i in (0,4,8,12,16):
        r = 5.7 if i%8==0 else 2
        path = [p(j/bays,i/16,4.3) for j in range(bays+1)]
        m.tube(paint if i==8 else TEAK if i%8==0 else CORD,path,r,8)
        if i%8==0:
            for end,s in ((0,-1),(-1,1)):
                x,y,z = path[end]
                m.tube(GOLD,[(x-s*2,y,z),(x+s*6,y,z)],r*1.08,8)
    for u in (0,1):
        # The front and rear bows are tied into the head beams at three points.
        x,y,z = p(u,.5)
        m.box(TEAK,(x,0,eaves-2),(10,2*half+18,12),.8)
        m.box(paint,(x,0,(eaves+z)/2),(9,9,z-eaves+2),.7)
        for s in SIDES:
            m.beam(TEAK,(x,s*half,eaves-3),(x,0,z-8),8)
    m.block((mid,0,eaves+rise*.44),(span,half*2.18,rise*.91))


def cabin(h):
    """A reed hood for the transfer ship, a painted house on the two-master."""
    m,l = h.m,h.length
    arched = h.n==1
    left,right = (-.288*l,-.101*l) if arched else (-.279*l,-.112*l)
    deck = h.deck+1
    half = h.beam*(.26 if arched else .244)
    eaves = deck+(139 if arched else 161)
    paint = VERMILION if not arched else INDIGO
    for side in SIDES:
        _screens(h,side,left,right,side*half,deck,eaves,paint,arched)
    _crown(h,left,right,half,eaves,paint,arched)
    # Standing tools and a water chest under the after end. Keep the
    # view from the mast through the open centre to the tiller clear.
    for s in SIDES:
        y = s*(half-34)
        m.box(TEAK,(left+47,y,deck+18),(80,52,37),1.85)
        m.box(CEDAR,(left+47,y,deck+38),(81,54,6),.85)
        for x in (left+23,left+71):
            m.box(BLACK,(x,y,deck+20),(5,55,42),.64)
        m.block((left+47,y,deck+20),(81,54,42))


def gallery(h):
    """Raised working deck with a mast partner, knees and an open balustrade."""
    m = h.m
    left,right = -h.length*.308,-h.length*(.111 if h.n==2 else .127)
    center = (left+right)/2
    span = right-left
    w = h.beam*(.292 if h.n==2 else .271)
    deck = h.deck+1
    z = deck+(110 if h.n==2 else 99)
    mast = h.length*(-.245 if h.n==2 else -.257)
    paint,_,edge = colours(h)
    for s in SIDES:
        y = w*s
        for j in range(5):
            x = left+span*j/4
            m.box(TEAK,(x,y,(z+deck)/2+34),(11,12,z-deck+71),1.35)
            m.box(GOLD,(x,y,z+68),(14,14,6),1.45)
            m.box(edge,(x,y,z-15),(13,14,12),.89)
            if j==4:
                continue
            mid = x+span*.125
            m.box(paint,(mid,y,z-29),(span/4-9,6,34),.85)
            m.box(GOLD,(mid,y+s*3,z-30),(span/4-21,2.5,4),.62)
            for k in range(3):
                m.box(CEDAR,(x+span*(k+1)/16,y,z+33),(3.5,4.6,61))
            for sign in SIDES:
                m.beam(TEAK,(mid,y,z-64),(mid+sign*span*.115,y,z-88),7)
        # The eleven short deck planks span the full lengthwise ledgers.
        m.box(TEAK,(center,y*.946,z-14),(span+13,16,16),1.5)
        m.box(TEAK,(center,y,z+57),(span+16,13,12),1.25)
        m.box(paint,(center,y,z+12),(span+11,12,11),1.2)
        m.box(TEAK,(center,y,z-56),(span+12,9,15),1)
        m.block((center,y,(deck+z+60)/2),(span+10,13,z-deck+60))
    # Plank around the mast, and finish the opening with a hardwood collar.
    collar = 13
    for j in range(11):
        u = left+span*(j+.5)/11
        width = span/11-.38
        if abs(u-mast)<width/2+collar:
            for side in SIDES:
                m.box(WOOD,(u,side*(w+collar)*.5,z-4),(width,w-collar,9),1)
        else:
            m.box(WOOD,(u,0,z-4),(width,w*2,9),1)
    for side in SIDES:
        m.box(TEAK,(mast,side*14,z+1),(54,10,10),1)
        m.box(paint,(mast+side*16,0,z),(14,25,12),1)
    m.block((center,0,z-5),(span,2*w,9))
    # Ladder from the inboard side of the hatch over the open front.
    for side in SIDES:
        y = -w*.52+side*23
        m.beam(TEAK,(right+48,y,deck),(right-3,y,z),7)
    for j in range(1,5):
        m.box(CEDAR,(right+48-51*j/5,-w*.52,deck+(z-deck)*j/5),(15,49,6),1.15)
