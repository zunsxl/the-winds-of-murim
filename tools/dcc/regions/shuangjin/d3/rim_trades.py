"""Furniture made for the five premises on Shuangjin's east guild walk.

Measurements in cm. Front is -Y. Block heights are from the lower face.
Numbered surfaces index the second slot of the current piece. Timber,
linen, brass, porcelain and iron span the whole family.
"""
from math import cos, pi, sin

from build_shuangjin_details import BRASS, BLUE, CLAY, DISK, IRON, JADE, LINEN, WOOD, fold
from . import registry as shop

SIDES = (-1, 1)
# Tea, fibre and packing materials on the trade sheet.
TEA, CAKE, LEAF, PAPER, REED, CANVAS, PLANK, INDIGO, STRAW = 0, 1, 2, 8, 10, 11, 12, 13, 14


def manifest_counter(m):
    """Wide return for unsigned manifests. Sealed copies wait in the left tray."""
    shop._end_frames(m)
    for z in (39.5, 61.8):
        m.block((0, 0, z), (137, 58, 3.6), WOOD, .51)
        m.block((0, -29.3, z+.4), (129, 1.05, 2.65), shop.CLOUD, .27)
    for x in (-33, 33):
        m.block((x,-2,65.32), (62,52,12.82), WOOD, .46)
        shop._frame(m, x, -29, 66.1, 64.9, 13.25, WOOD)
        shop._pull(m, x, -29.6, 74.5)
        for hand in SIDES:
            shop._peg(m, x+hand*26, -29.54, 72.3, .84, BRASS)
    for x in (-19, 20):
        m.block((x, -1, 17.6), (3.1, 54, 44.4))
    for j, x in enumerate((-41.8, 0, 43)):
        # Each tray has two side lips and a label set into the pull rail.
        y = (-12, 0, -6)[j]
        width = 34 if j == 1 else 39
        m.block((x, y, 43), (width, 44, 1.6))
        m.block((x, y-21, 44.4), (width, 2.2, 8.1), WOOD, .4)
        for a in SIDES:
            m.block((x+a*(width/2-1), y, 44.35), (2, 41.7, 5))
        m.block((x, y-22.31, 46.5), (17, .72, 4.43), BRASS, .25)
        m.block((x, y-22.72, 47.02), (13, .28, 3.1), LINEN, .08)
        if j != 1:
            for i, tint in enumerate((BLUE, shop.RED) if not j else (JADE,)):
                shop._folio(m, x+1.6*i, y-1, 44.55+i*5.22, 29, 32, 5.21, tint)
        shop._ticket(m, x-9, -29.96, 42, 14+j, shop.RED if j != 1 else IRON)
        for i in range(2+j):
            shop._roll(m, x-11.4+i*7.4, -24+j*2, 21.7, 3.68, 45, LINEN, BLUE)
    # Echo the twin ripples of the sign in two lines of incised brass.
    for j in range(2):
        wave = [(x, -31.59, 81.5+2.37*j+1.23*cos(pi*x/21)) for x in range(-63,64,3)]
        m.cord(wave, .43, BRASS, 6)


def _ribbon(m, x, width, thickness, path, finish):
    """A thin strip with a solid edge following a Y/Z section."""
    m.loft([[(x-width/2,y,z+thickness), (x+width/2,y,z+thickness),
             (x+width/2,y,z), (x-width/2,y,z)] for y, z in path], finish)


def rubbing(m):
    """Inked woodblock and palm rubber with a loop of its bound handle exposed."""
    w, d, h = m.size
    m.block((0, 0, 0), (w, d, 2.7), WOOD, .49)
    m.block((0, 0, 2.58), (w-3, d-3, 1.17), shop.RED, .33)
    for a in SIDES:
        m.block((a*31, 0, 2.62), (1.9, 42, 1.82), WOOD, .39)
        m.block((0, a*20.8, 2.58), (63, 1.9, 1.81), WOOD, .34)
    # A raised woodblock. Leave a portion of the ruled grid uncovered.
    m.block((-7, 0, 3.73), (43, 34, 4.13), WOOD, .54)
    m.block((-7, 0, 7.8), (40, 31, .64), IRON, .12)
    for i in range(5):
        m.block((-24+7*i, -2, 8.39), (.37, 22, .56), WOOD, .09)
        for j in range(3):
            m.block((-21+7*i, -8+j*5, 8.39), (2.8+i%2, 1.68, .55), IRON, .1)
    m.block((-7, -13.27, 8.44), (35, .61, .52), WOOD, .12)
    # A sheet is caught under the rubbing pad. Ink stays on the printing
    # side. Its far edge turns up against the wound end of the paper roll.
    section = [(-4,8.91), (0,8.93), (6,8.96), (9,9.4), (11,11), (12,14),
               (12.22,18), (12.95,21), (14,22), (16.5,22.3), (18,21.1)]
    _ribbon(m, -7, 37, .29, section, LINEN)
    m.cord([(-27,16,19.4),(13,16,19.4)], 2.78, LINEN, 16)
    for a in SIDES:
        x = -7+a*20.5
        m.cord([(x-a,16,19.4),(x+1.5*a,16,19.4)], 1.03, WOOD, 12)
        m.block((x, 16, 3.65), (2, 5.7, 15.5), WOOD, .44)
        shop._peg(m, x, 13.11, 16.4, .71, BRASS)
    m.spin((-8,3,9.2), (19,12,3.8), DISK, 3)
    m.spin((-8,3,12.8), (17,10,1.44), DISK, WOOD)
    palm = [(-8+6.36*cos(j*pi/12),3,13.3+6.26*sin(j*pi/12)) for j in range(13)]
    m.cord(palm, 1.22, WOOD, 10)
    # Short-handled horsehair ink brush in its shallow porcelain dish.
    m.spin((22,-4,3.68), (15,21,4), [(.64,0),(.72,.18),(1,.93),(.94,1),(.79,.64)], JADE)
    m.spin((22,-4,6), (12,16,.64), DISK, IRON, 16)
    m.spin((22,-3,6.45), (8,8,10), [(.95,0),(1,.11),(.74,.75),(.7,1)], IRON, 18)
    m.spin((22,-3,15.6), (6.5,6.5,4.7), DISK, BRASS, 16)
    m.spin((22,-3,19), (4,4,h-19), [(.89,0),(.8,.3),(1,.89),(.93,1)], WOOD, 14)
    for z in (23,24.5,26):
        m.spin((22,-3,z), (3.84,3.84,.54), DISK, shop.RED, 14)
    m.hulls.extend([((0,0,0),(w,d,8)), ((-7,13,8),(44,10,14)), ((22,-3,8),(7,8,h-8))])


def _ink(m, x, y, z, w, h, pigment):
    """A brush mark has a square heel and a narrower, slightly offset tip."""
    m.loft([[(x+.06*i+a*w*(.5-.11*i),y+b*.08,z+i*h)
             for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))] for i in (0,1)], pigment)


def _proof(m, x, y, z, drop, index):
    """Paper curves back beneath the clip, then forward at the weighted edge."""
    width = 15+index%3
    levels = [(0,-1.14),(.75,-.72),(2,.03),(5,.58),
              (drop-4,.51),(drop-.9,.32),(drop,-.46)]
    def drape(u, w, a, b, near, far, shade):
        strips = [(r,s) for r,s in levels if a <= r <= b]
        m.loft([[(x+u+i*w/2, y+v+s, z-drop+r) for i,v in
                 ((-1,near),(1,near),(1,far),(-1,far))] for r,s in strips], shade)
    drape(0, width, 0, drop, 0, .21, LINEN)
    drape(0, width-.86, .75, 2, -.095, .04, shop.RED if index%4==0 else BLUE)
    # Broken columns of strokes taper off at different payments. Keep
    # the weave between impressions and leave a blank margin for the seal.
    drape(4.74, .29, 5, drop-4, -.1, .03, IRON)
    for j in range(3):
        u = x+2.43-3.61*j
        count = 3+(j*5+index)%4
        for i in range(count):
            off = 4.08*i+6.4
            dy = .51+.07*(off-3.2)/(drop-9)
            mark = IRON if j or index%3 else shop.RED
            _ink(m, u, y+dy-.048, z-off-1.75, 1.12+.54*sin(2*i+j), 2.05, mark)
            if (i+j+index)%3:
                _ink(m, u+.53, y+dy-.076, z-off-1.38, 1.37, .39, mark)
    stamp = shop.RED if index%2 else CLAY
    m.block((x-4.32,y+.52,z-drop+5.24), (3, .21, 3), stamp, .06)
    m.block((x-4.32,y+.40,z-drop+5.85), (1.91, .13, 1.78), LINEN, .04)
    m.block((x-4.85,y+.31,z-drop+6.59), (1.16, .14, .38), stamp, .04)
    m.block((x, y+.2, z-3.2), (2.91, 4.5, 6.3), WOOD, .48)
    shop._peg(m, x, y-2.1, z-.24, .72, BRASS)


def receipt_rack(m):
    w, d, h = m.size
    for hand in SIDES:
        x = hand*62
        m.block((x,0,0), (16, d, 6))
        m.block((x,0,5), (10, 12, h-7))
        for side in SIDES:
            m.cord([(x,21*side,5),(x,5.5*side,43)], 2.45, WOOD)
        for z in (10,42,176,185):
            m.block((x,0,z), (12, 13.5, 4.4), BRASS if z==176 else WOOD, .35)
    m.block((0,0,15), (131, 41, 3.69), WOOD)
    m.block((0,15,18.6), (126, 5.4, 7))
    for i in range(7):
        shop._roll(m, -42+i*13.6, -16+i%3, 23.58, 4.8, 28, LINEN, BLUE if i%3 else shop.RED)
    for row, height in enumerate((81,131,182)):
        m.block((0,0,height-4), (w, 8, 6), WOOD)
        m.block((0,-4,height-2.5), (116, 1.8, 2.6), shop.KEY, .28)
        for j in range(5):
            index = 5*row+j
            if index in (1,2,9,13):
                continue
            _proof(m, -44+j*22+.9*sin(index*4), -6.3, height, 34+index*7%11, index)
    m.block((0,0,h-5), (w-4, 13, 5), WOOD, .76)
    m.hulls.extend([((0,0,0),(137,44,33)), ((0,0,32),(w,22,h-32))])


def _shipping_case(m, x, y, bottom, w, d, height, seal):
    """Box with wide plank ends, twin bands and a numbered slip at the lock."""
    m.block((x, y, bottom), (w, d, height-5), PLANK, .74)
    front = y-d/2
    for j in range(3):
        m.block((x, front-.47, bottom+2+j*(height-9)/3),
                (w-3, 1.81, (height-9)/3-.4), WOOD, .5)
    m.block((x, y, bottom+height-5.4), (w+1, d+1, 5.4), PLANK, .79)
    for hand in SIDES:
        u = x+hand*w*.32
        m.block((u, y, bottom+.3), (4.4, d+3.7, height-.1), IRON)
        m.block((u, y, bottom+height-.38), (5.38, d+3, .92), BRASS, .17)
        m.block((x, front-.77, bottom+(3 if hand<0 else height-8)), (w+1, 2.3, 4.9), REED)
        for z in (4, height-5):
            shop._peg(m, u, front-1.96, bottom+z, .7, BRASS)
        # End-ring rope handles, tied on the top rail.
        u = x+hand*(w/2+.42)
        path = [(u, y+v, bottom+height+z) for v,z in
                ((-8,-7),(-8,-12),(-4,-16),(4,-16),(8,-12),(8,-7))]
        m.cord(path, 1.32, STRAW)
    m.block((x, front-1.68, bottom+height-15), (7, 1.61, 14.14), IRON, .41)
    shop._peg(m, x, front-2.48, bottom+height-11, 1.8, BRASS)
    stamp = BLUE if seal%3 else CLAY
    shop._ticket(m, x, front-2.48, bottom+height-10, 19+seal%4, stamp)
    for j in range(3):
        _ink(m, x+.26*sin(seal+j), front-3.98, bottom+height-20-1.76*j, 2.1, .94, IRON)
    m.block((x,front-4.01,bottom+height-26), (2.85,.22,2.85), stamp, .07)


def tea_rack(m):
    """Three levels of receipts. One chest is sliding out towards the quay."""
    shop._shelf_unit(m, (16, 75, 134))
    for j, (x,y,z) in enumerate(((-40,1,16), (40,0,16), (-40,-12,75), (40,3,134))):
        _shipping_case(m, x, y, z, 72, 59, 49 if j<3 else 39, j)
    for j in range(2):
        shop._bale(m, -39+j*3, -3+j, 134+19.9*j, 67-4*j, 52, 19.5, CANVAS if not j else INDIGO)
    # Place a return ticket in the vacant berth, pinned to the exposed shelf.
    shop._ticket(m, 42, -41.79, 74.84, 15, CLAY)
    for x in (-70,70):
        m.block((x,-40.63,58), (13, 2.8, 14), REED)
        shop._peg(m, x, -42, 66, 2.62, BRASS)


def _cake(m, x, y, z, radius, height, paper=False, tile=CAKE):
    """A compressed disk whose centre records the press pin."""
    profile = [(.45,0),(.94,.028),(1,.21),(1,.68),(.944,.94),
               (.78,1),(.42,1),(.29,.87),(.27,.62),(.15,.6)]
    m.spin((x,y,z), (2*radius,2*radius,height), profile, PAPER if paper else tile, 22, .028)
    if paper:
        m.spin((x,y,z+height-.38), (radius*.79,radius*.79,.43), DISK, CLAY, 12)
        m.block((x,y,z+height), (radius*.36,radius*.36,.13), LINEN, .07)


def open_chest(m):
    """Packed cakes, loose straw and a hinged label inside the raised lid."""
    w, d, h = m.size
    for sign in SIDES:
        m.block((sign*34,-2,0), (10,69,7), WOOD)
        m.block((sign*51,-2,11), (6,69,28), PLANK, .71)
        m.block((0,sign*31-2,11), (102,5,28), WOOD)
        for side in SIDES:
            m.block((sign*49,side*31-2,5), (8.33,8.18,35), IRON, .74)
            for z in (9,34):
                shop._peg(m, sign*49, side*35.1-2, z, .94, BRASS)
    m.block((0,-2,6), (w,70,6))
    m.block((0,-2,11.7), (97,56,12), STRAW, 1.7)
    for level in (11,34):
        m.block((0,-36,level), (100,3.3,4), REED)
    m.block((0,-37,27), (12,2.66,10), IRON)
    shop._pull(m, 0, -38.52, 31)
    # Carved shipping docket stands proud of the raised lid.
    m.block((0,31,35), (106,5,h-35), PLANK, .91)
    m.block((4,28.17,44), (82,1.57,37), REED, .68)
    for u in (-42,42):
        m.block((u,27.1,39), (5,3,47), IRON)
        m.cord([(u-6,28.6,37),(u+6,28.6,37)], 3.39, BRASS, 12)
        m.cord([(u,9,37),(u,27,63)], 1.09, BRASS)
    m.block((14,26.94,50), (35,1.15,24), PAPER, .25)
    for j in range(6):
        x = 26-4.77*j
        for i in range(2 if j==5 else 3+j%3):
            z = 69-3.66*i
            _ink(m, x, 26.31, z, 1.91 if i%2 else .92, 2.56, IRON)
            if not (j+i)%3:
                _ink(m, x+.1, 26.19, z+.59, 3, .71, IRON)
    m.block((4,26.26,52), (5,.38,5), CLAY, .12)
    m.block((4,26.03,52.66), (3.61,.21,3.61), PAPER, .05)
    for j,(x,y,levels) in enumerate(((-31,5,4),(3,3,3),(31,-10,4))):
        radius = (15.6,15.74,13.77)[j]
        for level in range(levels):
            _cake(m,x+.71*sin(level),y,23.6+6.6*level,radius,6.6,level!=levels-1 or j==1)
    # Straw ends caught on the front mortise, several turning back into the box.
    for j in range(24):
        x = -38+1.53*j
        m.cord([(x-5,-24,21), (x,-26,35+3*cos(j)), (x+3*sin(j),-28.8,42),
                (x+6*sin(j),-32.6-j%4,40+1.37*cos(j))], .59, STRAW if j%4 else LINEN, 5)
    m.hulls.extend([((0,-2,0),(w,70,45)), ((0,31,38),(106,6,h-38))])


def _weight(m, x, y, z, scale):
    """Brass weights with waisted necks, a flat bearing and a stamped top."""
    profile = [(.85,0),(1,.06),(.91,.43),(.8,.63),(.51,.69),
               (.38,.71),(.38,.85),(.6,.88),(.59,.97),(.54,1)]
    m.spin((x,y,z), (6*scale,6*scale,7*scale), profile, BRASS, 16)
    m.spin((x,y,z+6.92*scale), (1.9*scale,1.9*scale,.13), DISK, IRON, 8)


def balance(m):
    """Equal-arm tea scale. Each pan hangs on its own three-point bridle."""
    w, d, h = m.size
    for x in (-54, 54):
        m.block((x,0,0), (15,d,5.8), WOOD, .85)
        for a in SIDES:
            m.block((x,a*27,1), (16,6,5.1), IRON)
    m.block((0,0,5), (w,46,5.16), WOOD, .89)
    m.block((0,0,10), (w-2,44,1.48), REED)
    # Braced upright with a knife-edge pivot standing clear of the post.
    m.block((0,6,11.31), (20,23,5.23), IRON, 1.04)
    m.block((0,6,16), (9,11,h-19), WOOD, .91)
    for a in SIDES:
        m.cord([(a*32,7,10),(a*13,7,35),(a*3,7,62)], 2.19, WOOD)
        m.block((a*32,7,11), (10,8,4), BRASS)
    for z in (19, 46, 79, 96, 106):
        m.block((0,6,z), (11,12,4.4), BRASS)
        shop._peg(m, 0, -.25, z+2.2, 1.09, IRON)
    m.block((0,6,h-4), (15,16,4), WOOD)
    m.cord([(0,4,98),(0,-9,98)], 2.31, IRON, 16)
    m.block((0,-3,95.1), (108,5.5,5.7), WOOD, .7)
    m.block((0,-3,91.3), (10,7,12.9), BRASS, .81)
    shop._peg(m, 0,-7.33,98,3.79,BRASS)
    shop._peg(m, 0,-7.88,98,2.34,IRON)
    m.cord([(0,-6,102),(0,-6,113)], .61, BRASS)
    for hand in SIDES:
        for j in range(1, 9):
            m.block((hand*(6.7+4.63*j),-5.9,96.2), (.65,.56,2.79 if j%4==0 else 1.69), BRASS, .09)
        # The brass line finishes at a pierced ring on the top of the pan.
        x = hand*50
        m.block((x,-3,93), (4,7.5,10.01), BRASS, .61)
        m.hoop((x,-3,90.4), (3,4.2), .78, IRON, vertical=True)
        m.spin((x,-3,33), (39,39,9.97),
               [(.33,0),(.52,.1),(.83,.5),(1,.92),(1,1),
                (.96,1),(.88,.7),(.64,.33),(.37,.22)], BRASS, 32)
        m.hoop((x,-3,42.6), (19.1,19.1), .68, IRON)
        for i in range(3):
            phi = (i*2/3+.5)*pi
            u,v = x+18.96*cos(phi),-3+18.96*sin(phi)
            m.cord([(u,v,42),(u,v,44.4),(x,-3,87.2)], .47, BRASS, 7)
            m.spin((u,v,41.98), (2.43,2.43,2.56), DISK, BRASS, 10)
    _cake(m, -50, -3, 35.08, 11.35, 4.4, True)
    for u,v,scale in ((-3,0,.85),(2,3,.76),(1.7,-2,.63)):
        _weight(m, 50+u, -3+v, 35.15, scale)
    # Empty sockets in the box match the three missing weights.
    m.block((11,-14,11.35), (57,12,4.66), WOOD, .51)
    for j in range(7):
        x = 8*j-13
        scale = 1.11-j*.115
        m.spin((x,-14,15.92), (7*scale,7*scale,.22), DISK, IRON, 12)
        if j not in (2,3,4):
            _weight(m, x, -14, 16.04, scale)
    m.hulls.extend([((0,0,0),(w,d,16)), ((0,4,16),(14,15,h-16)),
                    ((0,-3,93),(108,9,10))])
    for hand in SIDES:
        m.hulls.append(((hand*50,-3,33),(39,39,14)))


def weighing_counter(m):
    """Deep counter with a long drawer and pierced doors at either end."""
    shop._end_frames(m)
    m.block((0,0,60.6), (177,68,3.91), WOOD)
    for side in SIDES:
        x = side*56
        m.block((side*28,0,18), (5,67,42.6))
        shop._frame(m, x, -34, 18.9, 52, 41.3, 11)
        for i in (-1,1):
            m.block((x+i*19,-34.1,21), (1.93,1.64,36.8), WOOD, .38)
        shop._pull(m, x-side*16.2, -35.08, 41)
        shop._peg(m, x+side*20, -35.05, 51, 1.22, IRON)
        m.block((side*83,-35.12,30), (5.61,2.71,17), IRON)
        shop._peg(m, side*83, -36.39, 39, .92, BRASS)
        for y in (-35,35):
            m.block((side*90,y,.62), (7.88,8.11,8.3), BRASS, .54)
    m.block((0,0,36.8), (55,66,3.8))
    for j in range(5):
        shop._roll(m, -18+9*j, -27+1.38*(j%3), 22.58, 4.43, 36, BLUE if j%3 else LINEN, BRASS)
    for i in range(2):
        shop._folio(m, 3*i-3, -11, 40.5+i*7, 33, 40, 6.93, BLUE if i else shop.RED)
    shop._frame(m, 0, -35.6, 65.1, 136, 12.2, shop.KEY)
    m.block((0,-5,64.2), (134,59,11.98), WOOD, .45)
    for x in (-48,48):
        shop._pull(m, x, -36.17, 73.8)
    m.block((0,-37.46,66.4), (11,2,11.67), BRASS, .42)
    shop._peg(m, 0,-38.55,72,1.39,IRON)


def tasting_tray(m):
    """Cut tea, an open paper jacket and a short-handled brass scoop."""
    w, d, h = m.size
    m.block((0,0,0), (w,d,2.8), WOOD, .65)
    m.block((0,0,2.65), (w-4,d-4,1.1), REED)
    for hand in SIDES:
        m.block((hand*34.6,0,2.31), (2.2,d-2,3.83), WOOD)
        m.block((0,hand*21.4,2.32), (w-1,2.24,3.83), WOOD)
        m.block((hand*34.7,0,5.94), (2.38,18,1.36), IRON, .22)
    for i in range(4):
        _cake(m, -17+1.23*cos(i*2), -2+sin(i), 3.69+i*5.49, 13.86, 5.5, i<3)
    m.block((13.5,2,3.66), (34,27,.61), PAPER, .2)
    # One edge of the wrapper is turned up around the loose leaves.
    _ribbon(m, 13.5, 34, .32, [(14.32,4.12),(16,4.31),(17.5,6.7),(18.1,12),(19,14)], PAPER)
    m.spin((14,3,4.26), (25,17,5.65), [(1,0),(.79,.55),(.32,1)], LEAF, 18, .12)
    for i in range(45):
        a = 2.4*i
        q = (i/44)**.63
        x,y,z = 14+12.96*q*cos(a),3+9.26*q*sin(a),4.09+5.55*(1-q**2)
        m.cord([(x-1.3,y+.5,z-.69),(x,y,z+.75),(x+1.23,y-.61,z)], .41, TEA if i%3 else LEAF, 5)
    m.spin((5,-14,3.73), (12,8,4), [(.45,0),(1,.84),(.96,1),(.84,.83),(.42,.36)], BRASS, 18)
    m.cord([(10,-14,6.64),(14,-14,6.82),(29,-13,8.4)], 1.16, WOOD, 10)
    m.cord([(10,-14,6.65),(14,-14,6.84)], 1.33, BRASS, 12)
    m.hulls.extend([((0,0,0),(w,d,6)), ((-17,-2,6),(29,29,h-6)), ((13,7,6),(34,22,6))])


def _tallies(m, x, y, z, number):
    """A pair of slips on one pin. Both have the same edge cuts."""
    shop._peg(m, x, y+.1, z, 1.18, BRASS)
    m.cord([(x,y+.84,z),(x,y-2,z)], .92, IRON)
    for hand in SIDES:
        u = x+hand*2.36
        drop = 21+2*(number%4)
        m.cord([(x,y-1.17,z),(u,y-1.36,z-3),(u,y-.57,z-6)], .58, BLUE if number%2 else CLAY)
        m.block((u,y-.59,z-drop-3), (4.37,1.24,drop), WOOD, .33)
        shop._peg(m, u, y-1.23, z-6, .5, BRASS)
        m.block((u,y-1.25,z-drop-1), (3.32,.64,3.01), shop.RED, .13)
        for j in range(1+number%4):
            _ink(m, u-hand*1.16, y-1.22, z-10-2.23*j, 1.95, .98, IRON)


def tallies(m):
    """Matched tallies above an array of rolls. One pair is out with the clerk."""
    shop._shelf_unit(m, (16, 62, 94, 134))
    # Fanned trays of deeds on one side. Lock the valuable registers opposite.
    shop._frame(m, 34, -22.68, 16.53, 71.82, 45.2, 9)
    for u in (16,52):
        shop._pull(m, u,-23.24,42.8)
    for i in range(4):
        shop._folio(m, -39+2.38*cos(i*2.6), 1.8*sin(i*3), 15.93+i*8.5,
                    51+2*i, 37, 8.51, (BLUE,CLAY,JADE,BLUE)[i])
    for x in (-54,-18,18,54):
        for i in range(3 if x<0 else 2):
            shop._roll(m,x-10+i*10.6,-16+(i%2)*3,67.52,5.49,32,LINEN,BLUE if i else shop.RED)
    for x in (-36,0,36):
        m.block((x,0,62), (2.71,41,28.84))
    for i in range(4):
        x = 36*i-54
        if i != 2:
            shop._folio(m, x,-.61,93.93,32,35,8.39,shop.RED if i else BLUE)
            shop._folio(m, x,1.87,102.28,31,31,7.61,BLUE)
    m.block((0,-19,165), (165,9,9), WOOD)
    m.block((0,-23.44,166), (151,.6,6.84), shop.KEY, .17)
    for i in range(10):
        if i != 4:
            _tallies(m, -63+14*i, -24,169,i)
    m.block((0,0,182.8), (77,54,5.1), WOOD)
    m.block((0,-26.99,183.56), (70,.91,3.76), shop.CLOUD, .25)


def _pannier(m, x, base, left):
    """Strapped, lidded case with a flush front flap and a hanging docket."""
    m.block((x,0,base), (49,49,3.82), WOOD)
    m.block((x,0,base+3.53), (47.2,47.2,34), BLUE if left else shop.RED, .92)
    m.block((x,0,base+36), (49,49,5.69), WOOD, .74)
    for side in SIDES:
        m.block((x+side*19,0,base+2.66), (3.23,50,39.43), WOOD)
        m.block((x+side*19,0,base+37.22), (5.7,50.74,4.81), BRASS)
        shop._peg(m, x+side*19,-25.37,base+39.4,.92,IRON)
    for z in (5.9,29.2):
        m.block((x,-23.38,base+z), (41,1.24,3.1), shop.CLOUD)
    m.block((x-5,-24,base+14), (16,1.11,11.63), LINEN)
    for j in range(3):
        for i in range(3-j%2):
            _ink(m, x-1.2-3.86*j, -24.5, base+22-i*2.8, (1.73,.93,1.52)[i], 1.71, IRON)
    m.block((x+10,-24.5,base+30), (6,2.31,9.82), IRON)
    shop._ticket(m, x+10, -25.72, base+35, 19 if left else 15, shop.RED)
    m.cord([(x-9,0,base+41),(x-6,0,base+46),(x+6,0,base+46),(x+9,0,base+41)], 1.41, IRON)


def courier(m):
    """Two panniers on a sprung pole. Store the load in a low oak cradle."""
    w, d, h = m.size
    # The pole is slightly bowed even as the cases rest on the bench.
    for a in SIDES:
        x = a*60
        m.block((x,0,0), (12,d,6), WOOD, .87)
        for side in SIDES:
            m.block((x,side*29,5.47), (9,9,17.54), WOOD)
            m.block((x,side*29,8), (11,11,4.27), BRASS)
        m.block((x,0,20.89), (9,67.83,6.11), WOOD)
        m.block((a*34,20,26), (7.6,8.7,119), WOOD)
        m.cord([(x,20,29),(a*34,20,84)], 2.17, WOOD)
        for z in (33,116,139):
            m.block((a*34,20,z), (8.25,9.47,4.08), BRASS, .59)
        m.block((a*34,8,142), (9,37,6.68), WOOD)
        for v in (-7,7):
            m.block((a*34,v,147), (8.71,5,9.82), WOOD)
        m.hulls.append(((a*34,16,28),(10,15,119)))
    m.block((0,0,24), (171,64,5.4), WOOD, .87)
    m.block((0,20,111), (69,5.92,6.18), WOOD)
    m.block((0,20,38), (72,6.41,6), WOOD)
    m.block((0,0,29), (42,37,5), WOOD)
    # A return tube with cap and bronze keeper is still on the rack.
    for j in (-1, 0, 1):
        x = j*11
        height = (56,66,47)[j+1]
        m.spin((x,0,33.45), (10,10,height), DISK, WOOD, 14)
        m.spin((x,0,height+26.04), (10.7,10.7,8.1), DISK, BRASS, 14)
        m.spin((x,0,height+31.73), (10.96,10.96,5.77), DISK, shop.RED, 14)
        m.spin((x,0,46-j*6), (10.7,10.7,12), DISK, LINEN, 14)
    m.block((0,-7.6,43), (36,5,5), WOOD)
    for x in (-17,17):
        m.block((x,0,33), (4,18.5,16), WOOD)
    # Cross-section of the bent pole, including the brass shoes on each end.
    def level(x):
        return h-4-9*(x/86)**2
    path = [(x,0,level(x)) for x in range(-86,87,2)]
    m.cord(path, 2.93, WOOD, 10)
    m.cord([(x,0,level(x)) for x in range(-17,18)], 3.76, BLUE, 12)
    for hand in SIDES:
        x = 60*hand
        for tip in (17,58,64,81):
            u = tip*hand
            m.cord([(u-1.62,0,level(u-1.62)),(u+1.62,0,level(u+1.62))], 3.9, BRASS, 12)
        _pannier(m, x, 29.33, hand<0)
        # Hemp swings touch the case cleats at all four corners.
        for side in SIDES:
            for end in SIDES:
                m.cord([(x+side*19,end*24,68), (x+side*19,end*24,76),
                        (x+side*11,end*13,106), (x+side*1.7,end*2,level(x))], .91, LINEN)
        m.hulls.append(((x,0,29),(51,51,45)))
    m.hulls.extend([((0,0,0),(w,d,29)), ((0,0,29),(38,25,73)), ((0,0,140),(w,13,h-140))])


def council_table(m):
    """Long, open apron table. Keep opposing knees clear below the two bays."""
    w, d, h = m.size
    m.block((0,0,h-5.1), (w,d,5.1), WOOD, .88)
    m.block((0,0,h-6.42), (w-3,d-3,1.61), shop.RED, .32)
    m.block((0,0,h-10), (w-6,d-6,3.74), WOOD)
    for hand in SIDES:
        x = hand*84
        m.block((x,0,15), (6.5,76,7.6), WOOD)
        m.block((x,0,58), (7,76,13), WOOD)
        m.block((x+hand*3.56,0,60.5), (1,57,7.6), shop.CLOUD, .32)
        for side in SIDES:
            y = side*34
            m.block((x,y,0), (10.5,10.5,4), BRASS, .67)
            m.block((x,y,3.66), (9,9,68), WOOD, .84)
            for z in (7,55):
                m.block((x,y,z), (10,10,4.3), shop.RED)
            shop._peg(m, x,y+side*4.47,64,1.39,BRASS)
            # Pierced spandrel beneath a clipped corner of the apron.
            for j in (0,1):
                path = [(x-hand*u,y,z) for u,z in
                        ((2,38+8*j),(11,41+8*j),(15,49+8*j),
                         (22,54+5*j),(33,55+5*j),(37,65))]
                m.cord(path, 2.14, WOOD, 8)
            shop._peg(m, x-hand*13.2,y+.55*side,48.3,2.32,BRASS)
            m.hulls.append(((x,y,0),(11,11,65)))
        m.block((0,hand*34,60), (168,7,10.6), WOOD)
        m.block((0,hand*37.6,62), (138,1.12,5.63), shop.FLOWER, .21)
        for i in range(-3,4):
            shop._peg(m, 22*i,hand*37.91,58.51,1.71,BRASS)
            m.block((22*i,hand*35,55.7), (5,5.86,5), WOOD, .43)
    m.block((0,0,17.17), (174,7.33,6.54), WOOD, .51)
    m.hulls.extend([((0,0,59),(w,d,h-59)), ((0,0,17),(172,8,7))])


def harbor_chart(m):
    """A table scroll. Trace both canals, the cross cut and landmark positions.

    The long paper axis points north. Turn the canal schedules at 1:630.
    Keep the monuments as small ink outlines, with three loose brass seals
    between the guild and the river for planning the day's rounds.
    """
    w, d, h = m.size
    m.block((0,0,0), (98,56,.61), LINEN, .23)
    for hand in SIDES:
        x = hand*49.71
        m.cord([(x,-27,3.29),(x,27,3.29)], 3.14, LINEN, 22)
        m.cord([(x,-29,3.29),(x,29,3.29)], 1.74, WOOD, 16)
        for side in SIDES:
            m.cord([(x,27.68*side,3.29),(x,28.85*side,3.29)], 2.27, BRASS, 16)
            m.cord([(x,21*side,3.29),(x,22.39*side,3.29)], 3.29, BLUE, 20)
        m.block((0,hand*26, .54), (95, .89, .23), shop.RED, .08)
        m.block((0,hand*24.81,.56), (95, .39, .12), IRON, .06)
    # Positions in metres converted to centimetres on the scroll.
    def point(east, south):
        return -south/6.3, east/6.3+6.38
    def wash(points, radius, ink):
        m.cord([(*point(e,n), .67) for e,n in points], radius, ink, 8)
    north = [(-192,-62),(-108,-62),(-78,-64),(-17,-64),(17,-64),(32,-57)]
    south = [(19,61),(8,72),(-17,72),(-62,72),(-89,75),(-139,75),(-192,70)]
    for cut in (north, south, [(-17,-64),(-17,-22),(-18,13),(-17,72)]):
        wash(cut,.64,BLUE)
    # Inked edge of the estuary and transverse loading jetties.
    wash([(-128,-257),(-138,-210),(-121,-160),(-142,-126),(-146,-62),
          (-143,-11),(-156,53),(-163,114),(-158,177),(-129,251)], .39, IRON)
    for i, u in enumerate((-201,-168,-143,-96,-34,12,34,104,143,166,189)):
        x, y = point(-143,u)
        m.block((x,y-1,.5), (1.15,6.8+1.4*(i%3),.39), WOOD, .11)
    for e, s in ((-118,105),(-22,-98),(-42,-205),
                 (18,-212),(108,-28),(112,92),(-52,225)):
        x,y = point(e,s)
        # Use smaller symbols for the two hilltop halls. At the edge
        # of the chart, anchor the mark by its tip inside the margin.
        inset = e > 100
        width,depth = (4.6,2.84) if inset else (5.12,4)
        if inset:
            y -= depth*.72
        m.block((x,y,.58), (width,depth,.32), shop.RED, .09)
        m.block((x,y,.82), (width-.88,depth-.82,.19), LINEN, .08)
        for j in (-1,0,1):
            m.block((x+j*1.08,y,.97), (.8,depth*(.55-.23*abs(j)),.22), IRON, .07)
    for east,south in ((-67,-159),(-44,41),(-90,201),(26,161),(54,-122)):
        x,y = point(east,south)
        for j in range(3):
            a = 2.2+.41*cos(j+east)
            m.cord([(x+j*1.6-2,y-.1,.62),(x+j*1.6-a*.5,y+a,.63),
                    (x+j*1.6+.91,y,.64)], .17, IRON, 6)
    for j, (x,y) in enumerate(((21,-3),(26,-8),(-5,15))):
        m.spin((x,y,.49), (5.57,5.57,2.35), DISK, BRASS, 14)
        m.spin((x,y,2.74), (3.71,3.71,2.67), DISK, JADE if j else CLAY, 16)
        m.spin((x,y,5.28), (3,3,1), DISK, BRASS, 14)
    m.block((-29,14,.57), (8,8,3.05), shop.RED)
    m.spin((-29,14,3.52), (6,6,5.67), [(1,0),(.62,.26),(.5,.68),(.93,1)], BRASS, 12)
    m.spin((-29,14,9.08), (6,6,h-9.08), DISK, shop.RED, 12)
    m.hulls.append(((0,0,0),(w,d,h)))


def _curtain(m, hand):
    """Gathered bed curtains drawn towards the post and bound with a soft tie."""
    rings = []
    for j in range(25):
        f = j/24
        waist = abs(2*f-.82)
        width = 6+24*waist**1.34
        center = hand*(86-width*.43)
        ring = []
        for side in SIDES:
            for i in range(23):
                t = (i if side<0 else 22-i)/22
                x = center+(t-.5)*width
                # Wrap the cloth over the front face of the rail, then
                # tuck the bound edge into the groove below the cornice.
                lip = max(0, min(1, (f-.73)*6))*(1-max(0, (f-.962)*23))
                y = -44.8-3.61*lip+(.28+1.51*waist)*sin(8*pi*t+.56*f*hand)
                z = 53+99*f+(1-f)**5*(2*cos(5*pi*t)+3*t)
                ring.append((x,y+side*.32,z))
        rings.append(ring)
    m.loft(rings, 6)
    m.hoop((hand*83.1,-44.8,93), (4.35,2.2), .79, 13)
    m.cord([(hand*80,-46,93),(hand*77,-48,89),(hand*76,-47,80)], .46, BRASS)
    m.spin((hand*76,-47,74), (4,4,6.53), [(1,0),(.49,.68),(.53,.84),(.42,1)], 7, 12)


def daybed(m):
    """Quiet upper room. Rolled bolster, cedar canopy and two folds of quilt."""
    w, d, h = m.size
    m.block((0,0,31), (w,d,6.88), WOOD, .92)
    m.block((0,0,36.81), (w-4,d-3,3.9), WOOD)
    for hand in SIDES:
        x = hand*90
        m.block((x,0,13), (6.8,86,6.41), WOOD)
        m.block((x,0,39), (5,88,25), 4)
        for z in (62,138):
            m.block((x,0,z), (7,86,5), WOOD)
        for y in (-21,0,21):
            m.block((x,y,43), (7.6,3.89,20.2), WOOD)
        for side in SIDES:
            y = side*42
            m.block((x,y,0), (9,9,6.2), IRON)
            m.block((x,y,6), (7.68,7.68,h-9), WOOD)
            for z in (8,25,62,137):
                m.block((x,y,z), (9.24,9.24,3.51), BRASS, .52)
            m.cord([(x,y,112),(x-hand*3,y,127),(x-hand*9,y,134),
                    (x-hand*23,y,139),(x-hand*39,y,142)], 2.6, WOOD, 10)
        m.block((0,hand*42,23), (182,6.9,8.6), WOOD)
        m.block((0,hand*42,141), (184,7.4,11.6), WOOD)
        m.block((0,hand*45.84,143.1), (145,.92,7.1), 13, .36)
        _curtain(m, hand)
    m.block((0,42,42), (184,5,34), WOOD)
    m.block((0,42,74), (191,9,6), WOOD)
    for x in range(-80,81,20):
        m.block((x,38.5,47), (3.8,5.1,27.6), WOOD)
    m.block((0,0,152), (w,d,3.74), 10)
    for hand in SIDES:
        m.block((hand*94,0,151), (6,d,9), WOOD, .82)
        m.block((0,hand*46,151), (w,6,9), WOOD, .81)
    fold(m, (0,0,39.86), (170,80,13.2), 5, 1)
    fold(m, (33,6,51), (82,59,8.82), 4, 2)
    fold(m, (38,9,58.31), (77,48,9.71), 8, 1)
    # A tubular bolster with piping and two round sewn end caps.
    m.cord([(-61,-28,62),(-61,28,62)], 11.78, 10, 24)
    for side in SIDES:
        m.cord([(-61,26.96*side,62),(-61,29*side,62)], 12.27, 14, 24)
        m.cord([(-61,28.63*side,62),(-61,29.44*side,62)], 10.47, 6, 24)
        m.cord([(-61,29.13*side,62),(-61,30*side,62)], 2.43, 12, 12)
    m.hulls.extend([((0,0,0),(w,d,56)), ((0,42,52),(w,10,27)), ((0,0,142),(w,d,h-142))])
    for hand in SIDES:
        m.hulls.append(((hand*90,0,50),(10,90,94)))


def document_slide(m):
    """Return signed receipts under the fixed grille at 059.

    Local X runs from the street to the clerk. After the quarter turn the
    two oak shoes seat at 42..66 and 77..87 cm inward from the front. The
    inside bead is two centimetres higher than the exposed sill.
    """
    m.block((16, 0, 0), (24, 43, 3.6), WOOD, .35)
    m.block((44, 0, 2), (10, 43, 1.6), WOOD, .24)
    m.hulls.extend([((16, 0, 0), (24, 43, 3.6)), ((44, 0, 2), (10, 43, 1.6))])
    # Fixed guides flank the moving board. The short polished slips sit
    # under the tray, with a little of each end visible at the shoulders.
    for hand in SIDES:
        m.block((11, hand*18.3, 3.58), (96, 7.4, 3.26), WOOD, .36)
        m.block((10, hand*19.1, 6.72), (89, 5.8, 5.21), shop.CLOUD, .39)
        m.block((11, hand*14.1, 4.97), (96, 5.2, 1.64), BRASS, .23)
        for x in (-31, -15, 6, 22, 43, 50):
            m.spin((x, hand*19.05, 11.83), (1.64, 1.64, .39), DISK, BRASS, 12)
        m.hulls.append(((11, hand*18.3, 3.6), (96, 7.4, 8.5)))

    m.block((0, 0, 6.6), (146, 31.6, 3.4), WOOD, .49)
    m.hulls.append(((0, 0, 6.6), (150, 31.6, 3.4)))
    for side in SIDES:
        m.block((0, side*14.83, 9.89), (146, 1.94, 2.75), shop.RED, .27)
        m.block((0, side*14.88, 12.59), (144, .68, .27), BRASS, .055)
        m.hulls.append(((0, side*14.83, 10), (146, 1.94, 2.85)))
        # Capped end grain, inset brass corner straps and a turned handhold.
        m.block((73.22*side, 0, 6.55), (3.55, 32, 6.66), WOOD, .32)
        m.block((75.4*side, 0, 7.78), (1.2, 22, 4.1), shop.KEY, .19)
        for hand in SIDES:
            m.block((side*71.6, hand*13.65, 13.12), (6.4, 3.57, .51), BRASS, .1)
            m.block((side*74.98, hand*13.65, 7.32), (.54, 3.57, 6.29), BRASS, .1)
            m.cord([(75*side, 12.65*hand, 9.91), (75.54*side, 12.65*hand, 9.91)], .59, IRON, 12)
            m.block((68.9*side, hand*10.5, 9.95), (4.33, 3.9, 5.52), WOOD, .44)
            m.block((68.9*side, hand*10.5, 15.4), (4.46, 4.01, .6), BRASS, .16)
        m.cord([(68.9*side, -11, 14.7), (68.9*side, 11, 14.7)], 1.12, shop.RED, 16)
        for cross in (-8.31, 8.31):
            m.cord([(68.9*side, cross-.67, 14.7), (68.9*side, cross+.67, 14.7)], 1.22, BRASS, 16)
        m.hulls.append(((70.7*side, 0, 10), (9.6, 32, 6)))

    # A recessed lacquer line separates the dispatch and return tickets.
    m.block((0, 0, 9.95), (2.1, 27.8, .33), shop.RED, .06)
    for x in (-12, 12):
        m.block((x, 0, 9.98), (1.42, 27.8, .18), BRASS, .035)
    for j in range(5):
        m.block((0, (j-2)*4.4, 10.23), (2.16, .76, .18), shop.FLOWER, .035)


EAST_GUILD = {
    10: manifest_counter, 11: rubbing, 12: receipt_rack,
    13: tea_rack, 14: open_chest, 15: balance, 16: weighing_counter,
    17: tasting_tray, 18: tallies, 19: courier,
    20: council_table, 21: harbor_chart, 22: daybed, 23: document_slide,
}
