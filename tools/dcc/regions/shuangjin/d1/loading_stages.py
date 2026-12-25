"""Four loading platforms on piles, two receiving courts and their cart ways.

Everything runs in world cm. The two junctions are on different segments
of the same angled seawall. The outer piles go down into the estuary bed,
while the wall carries the inner ledgers and the street behind them.
"""
from itertools import pairwise

PILE_TOE = -340
DECK = 176

# Outer edge, north and south ends, cross frames and rows of piles.
# Stay shoreward of the bridle of each existing moored junk. Keep the
# centre pier continuous and the water clear to the next boat.
STAGES = (
    (-17658, -23967, -22790.4, 4, 3),
    (-17705, -22209.6, -21070, 4, 3),
    (-17590, -15562, -14490.4, 4, 3),
    (-17555, -13909.6, -13102, 3, 3),
)

# The landward squares carry the arcades, with independent cross runs
# out to the pier. Paving at 195 clears the two quay crowns by 5 cm.
COURTS = (
    (-16423,-22246,-15782,-21010,195),
    (-16423,-22710,-15690,-22246,195),
    (-16416,-15490,-15840,-14420,195),
    (-16416,-14420,-15210,-14000,195),
)


def wall(y):
    return -16812.002+(y+24000)*65/14000


def _stations(a, b, count):
    return [a+(b-a)*i/(count-1) for i in range(count)]


def piles(stage):
    x0,y0,y1,frames,rows = stage
    return (_stations(x0+30,wall(y0)-77,rows),_stations(y0+45,y1-45,frames))


def _apron(m, stage, wood, tar, hemp):
    x0,y0,y1,frames,rows = stage
    # End the individual boards at the inclined seawall. The rectangular
    # collision extends a finger's breadth into the higher stone course.
    x1 = wall(y1)
    w,d = x1-x0,y1-y0
    centre = ((x0+x1)*.5,(y0+y1)*.5)
    # The stone cap overhangs its collision by 5 cm. Lap the walking
    # surface underneath the cap so a foot never crosses an open seam.
    m.block((centre[0]+4,centre[1],DECK-19),(w+8,d,38))
    m.box(wood,(*centre,DECK-14.4),(w,d,28))
    cuts = _stations(y0,y1,round(d/29)+1)
    for i,(a,b) in enumerate(pairwise(cuts)):
        x = wall(a)-.16
        # Stagger the scarf over a stringer. The small seams expose
        # the timber beneath the boards but stay within 4 mm of grade.
        division = (x+x0)*.5 + (0,108,-143,0,108)[i%5]
        for end,(l,r) in enumerate(((x0,division-.18),(division+.18,x))):
            # A slight arris catches the light on individual cuts. Start
            # each board at a different point in the grain across its width.
            sides = ((l+.075,a+.19),(r-.075,a+.19),(r-.075,b-.19),(l+.075,b-.19))
            u,v = .097*((i*7+end*5)%11),.281*((i+3*end)%7)
            div,mid = (l+r)*.5,(a+b)*.5
            rings = [[(s+(.62 if s<div else -.62)*trim,
                       t+(.62 if t<mid else -.62)*trim,DECK-depth)
                      for s,t in sides] for depth,trim in ((10,0),(.54,0),(0,1))]
            uv = [(u+.0024*(t-a),v+.0024*(s-l)) for s,t,_ in rings[-1]]
            m.loft(rings,wood,top_uv=uv)
            # Set the iron clenches below the walking surface of the court.
            # Do not lift the feet of the gear off the boards.
            pin = division+(-9 if not end else 9)
            y = (a+b)*.5+(-5 if end else 5)
            m.tube(tar,[(pin,y,DECK-2),(pin,y,DECK+.18)],2.8,6)
    xx,yy = piles(stage)
    for u in (*xx, xx[1]+108, xx[1]-143):
        m.box(wood,(u,centre[1],DECK-30),(26,d-6,42))
    for j,v in enumerate(yy):
        m.box(wood,(centre[0],v,DECK-64),(w-5,34,32))
        for i,u in enumerate(xx):
            # The face piles stand proud and take the rubbing timbers.
            tall = not i and j in (0,frames-1)
            cap = DECK+62 if tall else DECK-62
            m.tube(wood,[(u,v,PILE_TOE),(u,v,cap)],(19,17),10)
            m.block((u,v,(cap+PILE_TOE)*.5),(32,32,cap-PILE_TOE))
            if not i:
                m.tube(tar,[(u,v,-12),(u,v,16)],19.3,10)
                for side in (-1,1):
                    if 0 <= j+side < frames:
                        m.beam(wood,(u,v,-20),(u,yy[j+side],DECK-68),16)
                if tall:
                    m.tube(tar,[(u,v,cap+k) for k in (-15,-7,1.2,3.2)],(19,21,17,9),12)
                    for h in (24,29,34):
                        m.tube(hemp,[(u,v,cap-h-3),(u,v,cap-h+2)],19,12)
        for a,b in pairwise(xx):
            m.beam(wood,(a,v,-36),(b,v,DECK-64),19)
    for h in (-16,-90):
        m.box(wood,(x0+8,centre[1],DECK+h),(20,d-4,30),1.1)
    for v in (y0+10,y1-10):
        m.box(wood,(centre[0],v,DECK-34),(w-15,20,41))


def _court(m, bounds, stone, flags, pave):
    x0,y0,x1,y1,z = bounds
    width,depth = x1-x0,y1-y0
    mid = (x0+width/2,y0+depth/2)
    m.block((*mid,z-15),(width,depth,30))
    m.box(stone,(*mid,z-16.25),(width,depth,31.5))
    # Through courses on both traffic edges protect the lower stone.
    for x in (x0+24,x1-24):
        for a,b in pairwise(_stations(y0,y1,round(depth/142)+1)):
            m.box(stone,(x,(a+b)/2,z-10),(47.6,b-a-.46,20),.74)
    for j,(a,b) in enumerate(pairwise(_stations(y0,y1,round(depth/91)+1))):
        left,right = x0+48,x1-48
        cuts = _stations(left,right,round((right-left)/163)+1)
        for k in range(1,len(cuts)-1):
            cuts[k] += ((j*3+2*k)%5-2)*4
        # The wheel track weathers as a continuous grey strip. Keep
        # the dressed edges light where the handcarts stop to unload.
        for k,(l,r) in enumerate(pairwise(cuts)):
            m.box(flags if k in (0,len(cuts)-2) else pave,
                  ((l+r)*.5,(a+b)*.5,z-8),(r-l-.48,b-a-.42,16))


def platforms(m, wood, stone, flags, pave, tar, hemp):
    for stage in STAGES:
        _apron(m,stage,wood,tar,hemp)
    for court in COURTS:
        _court(m,court,stone,flags,pave)
