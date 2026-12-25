"""Stowage below a re-cut junk sail on pier one.

The ridge is high and off centre. A long fall to the east lets the
porters duck clear of the lashings without closing the view from land.
All dimensions in cm, measured from the skids on the piled deck.
"""
from math import cos, pi, sin, tau

from build_shuangjin_doors_props import (
    BLUE, BRASS, CANVAS, IRON, LINEN, SACK, SEAM, SIDES, WOOD,
)
from .quay_freight import FRESH_CUT, _binding, _seal, _timber
from .shipyard_stocks import CEDAR
from .stocks_lifting import INDIGO, _seize
from .stocks_work import OILSKIN, PATCH
from .wharf_cloth import bolt

RIDGE = -63
# Each cloth end overhangs the frames by 39 cm.
BENTS = (-265,265)
EAVES = ((-216,389),(216,354))


def _bents(m):
    # Both shoes of a bent carry cargo. The shorter shore leg is tied
    # back to the long one just below the cleats of the windward rail.
    for y in BENTS:
        m.box(WOOD,(0,y,10),(481,31,20),2)
        m.block((0,y,10),(474,30,20))
        _timber(m,(-233,y,323),(235,y,323),20,18)
        m.block((0,y,323),(455,16,20))
        for x,z in EAVES:
            a,b = (x,y,11),(x,y,z+4)
            _timber(m,a,b,19,19)
            m.block((x,y,z*.5),(20,20,z))
            _seize(m,a,b,z-52,9.5,4,1.6)
            for h in (32,65,306):
                m.box(IRON,(x,y,h),(20.6,21,8),.8)
                m.line(BRASS,[(x,y-12,h),(x,y+12,h)],1.95,10)
            _timber(m,(x,y,29),(x*.53,y,19),13,16)
            _timber(m,(x,y,249),(x*.6,y,322),15,13)
            _timber(m,(x,y,242),(x,.69*y,z-1),13,11,across=(1,0,0))
            _timber(m,(x,y,z-21),(RIDGE,y,461),13,14)
            _timber(m,(x*.45,y,323),(RIDGE,y,456),13,12)
        _timber(m,(RIDGE,y,313),(RIDGE,y,475),17,14)
    for x,z,r in [(-216,389,8),(216,354,8),(RIDGE,484,10)]:
        m.line(WOOD,[(x,-329,z),(x,329,z)],r,12)
        for end in SIDES:
            m.line(IRON,[(x,end*316,z),(x,end*326,z)],r+.74,12)
            m.line(CEDAR,[(x,end*328,z),(x,end*330,z)],r-.75,12)
        m.block((x,0,z),(r*2,652,r*2))


def _sheet(m):
    # One continuous sewn cover with short ridge, smooth catenary in
    # each half and a row of loose tongues on the leeward edge.
    def point(u,v):
        y = 608*u-304
        if v < 1/3:
            t = 3*v
            x,z = -216+153*t,400+100*t
        else:
            t = (v*3-1)*.5
            x,z = RIDGE+279*t,500-135*t
        fold = sin(pi*t)
        hollow = 9+10*sin(pi*u)**2
        wrinkle = 3*cos(tau*(u*7+.18*t))+1.8*sin(tau*(u*12-.36*t))
        return x+fold*wrinkle*.44,y,z+fold*(wrinkle-hollow)

    def swatch(i,j):
        if i in (1,46) or j in (1,28):
            return INDIGO
        if i in (2,9,18,29,38,45) or j in (2,27):
            return PATCH
        if 19<i<26 and 12<j<18:
            return CANVAS
        return OILSKIN

    def free(u,v):
        return .16*sin(pi*u)*sin(pi*(3*v if v<=1/3 else (3*v-1)*.5))**2

    bolt(m,(48,30),point,swatch,free=free,gauge=1.07,rim=LINEN,repeats=(16,10))
    for i in (1,9,18,29,38,46):
        u = (i+.5)/48
        for x,z in EAVES:
            y = 608*u-304
            _binding(m,[(x+dx,y+dy,z+dz) for dx,dy,dz in
                        ((-6,-3,-4),(-10,-2,1),(-7,-2,11),(0,-1,13),
                         (9,0,10),(10,1,-2),(6,2,-8),(-2,2,-9),(-6,2,-5))],1.42)
    # Shallow transverse valleys keep the high collar visible from
    # the ferry. Ends lift a little toward the open sea.
    for k in range(7):
        def flap(u,v):
            w = (k+u)/7
            t = 608*w-304
            swing = 5*sin(4*pi*u+k*.52)+7*cos(tau*2*w)
            drop = 32+12*sin(pi*u)+5*sin(17*w)
            return 216+v*(17+swing)+sin(v*pi)*4,t,365-drop*v
        bolt(m,(12,5),flap,lambda i,j: INDIGO if j==4 or k in (1,5) else OILSKIN,
             free=lambda u,v: .68*v**2,gauge=.91,rim=LINEN)
    m.block((0,0,375),(419,598,10))


def _stow(m):
    # Braced dunnage with an air gap under the cloth. The tarpaulin
    # follows three different tiers of cargo on the way down the back.
    for x in (-171,-48,72,172):
        m.box(WOOD,(x,0,10),(17,522,20),1.6)
    for i in range(20):
        m.box(WOOD if i%7 else FRESH_CUT,(0,(i-9.5)*25.3,24),(399,24.8,9))
    m.block((0,0,14),(398,507,28))
    for i in range(4):
        y = (i-1.5)*123
        level = (168,228,198,142)[i]
        # Oiled wicker-wrapped consignments. Cinch the narrow faces
        # at unequal heights and hang the waybill next to the knot.
        for x in (-113,13,131):
            h = level-(26 if x>90 and i!=2 else 0)
            w = 128 if x<100 else 107
            finish = (SEAM,SACK,BLUE,SACK)[(i+(x>0)+(x>100))%4]
            m.box(finish,(x,y,(h+28)/2),(w-3,119,h-28),12)
            for s in SIDES:
                dx = x+s*w*.28
                _binding(m,[(dx,y+p,z) for p,z in
                            ((-60,40),(-60,h-11),(-57,h-5),(-48,h+1),(48,h+1),
                             (57,h-5),(60,h-11),(60,40),(56,32),(48,29),
                             (-48,29),(-56,32),(-60,40))],1.85,6)
            for z in (h-26,49):
                a = w*.5-1
                turns = [(-a+11,-60),(a-11,-60),(a-3,-57),(a,-47),
                         (a,47),(a-3,57),(a-11,60),(-a+11,60),(-a+3,57),
                         (-a,47),(-a,-47),(-a+3,-57)]
                _binding(m,[(x+p,y+q,z) for p,q in turns+turns[:1]],1.49,6)
        m.block((0,y,(h+28)*.5),(370,119,h-28))
        m.block((-52,y,(level+28)*.5),(249,119,level-28))
    for i in (0,3):
        _seal(m,161,(i-1.5)*123+(-60 if not i else 60),83,-1 if not i else 1)
    # One heavy cover over the oldest eight bundles, slipping toward
    # the quayside. The open row leaves the stamped ties visible.
    def point(u,v):
        x,z = ((-194,68),(-192,123),(-188,151),(-184,165),(-179,172),
               (-173,174),(-150,175),(-118,175),(-69,175),(-24,175),
               (23,175),(61,175),(74,175),(85,174),(93,172),(103,164),(113,161))[round(v*16)]
        y = -236+462*u
        lift = max(0,min(60, (u-.077)*387))
        lift = min(lift,60-30*max(0,min(1,(u-.532)*6)))
        lift -= 55*max(0,min(1,(u-.792)*6))
        # At the high uncut row, turn the falling edge up over
        # the outer bundle instead of disappearing into the load.
        rise = max(0,min(1,(u-.39)*10,(.87-u)*10))*max(0,4*v-3)
        return (x+2.6*sin(34*u+v)+1.2*sin(64*u-3*v),y,
                z+lift+14*rise+2*cos(27*u+2*v))
    bolt(m,(40,16),point,
         lambda i,j: PATCH if i in (2,3,35,37) or j in (1,14) else INDIGO,
         free=lambda u,v: .23*max(0,1-v*6,(v-.79)*4),gauge=1,rim=OILSKIN)
    # Thin bamboo spacers below the ties vent the oiled cloth.
    for u in (.35,.70):
        y = -236+462*u
        bed = 228 if u<.5 else 198
        m.line(FRESH_CUT,[(-160,y,bed+3.68),(66,y,bed+3.68)],3.82,10)
    for u in (.35,.70):
        # Run the two handling straps over the looser cover. Lash
        # their eyes around the ends of the dunnage planks.
        y = -236+462*u
        h = 202 if u<.5 else 198
        path = [(-198,y,22),(-199,y,49)]
        path += [(a-1,b,c+1.9) for a,b,c in (point(u,j/16) for j in range(17))]
        path += [(131,y,h+6),(174,y,h+5),(187,y,h-11),(198,y,20)]
        _binding(m,path,2.48)


def shade(m):
    _bents(m)
    _stow(m)
    _sheet(m)
