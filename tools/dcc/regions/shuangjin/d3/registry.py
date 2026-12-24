"""D3 river guild offices. ART-026 dimensions and fittings in centimetres.

Front is -Y. The centre at the bottom of the finished piece is its Support.
Use the dry joinery atlas for lacquer, incised rails, tenons and nameplates.
"""
from math import cos, pi, sin

from build_shuangjin_details import BRASS, BLUE, CLAY, IRON, JADE, LINEN, WOOD, DISK

SIDES = (-1, 1)
RED = 8            # rubbed cinnabar
CLOUD = 12         # incised hardwood
KEY = 10           # square spiral inlay
FLOWER = 13        # gilded frieze
PEG = 0            # cross-cut end grain


def _peg(m, x, y, z, radius=.8, metal=PEG):
    m.cord([(x, y+.35, z), (x, y-.24, z)], radius, metal, 10)


def _pull(m, x, y, z, metal=BRASS):
    """Round escutcheon with a short pin and a pear-shaped drop handle."""
    _peg(m, x, y, z, 3.25, metal)
    _peg(m, x, y-.36, z, 2.3, IRON)
    m.cord([(x, y-.5, z), (x, y-2.55, z)], .74, metal, 10)
    m.cord([(x+sx, y-1.97, z+sz) for sx, sz in
            ((-.72, .7), (.72, .7), (1.3, -1.6), (2.4, -3.3), (2.2, -4.6),
             (1.2, -5.35), (-1.2, -5.35), (-2.2, -4.6), (-2.4, -3.3),
             (-1.3, -1.6), (-.72, .7))], .4, metal)


def _folio(m, x, y, z, w, d, h, wrap, binding=BRASS):
    """Board covers, paper fore edge and a strip of binding at the short side."""
    m.block((x, y, z+.58), (w-.9, d-.93, h-1.1), LINEN, .21)
    for level in (0, h-.65):
        m.block((x, y, z+level), (w, d, .65), wrap, .21)
    m.block((x-w/2+.7, y, z+.3), (1.46, d+.06, h-.6), wrap, .24)
    m.block((x+w*.24, y, z+h-.04), (1.62, d+.36, .26), binding, .08)
    m.block((x+w*.24, y-d/2+.15, z), (1.62, .74, h+.13), binding, .1)
    m.block((x+w*.24, y+d/2-.15, z), (1.62, .74, h+.13), binding, .1)


def _end_frames(m):
    """Frame and panel ends. The shadow below the top is a recessed neck."""
    w, d, h = m.size
    ex, ey = w/2-7, d/2-7
    m.block((0, 0, h-4.8), (w, d, 4.8), WOOD, .92)
    m.block((0, 0, h-6.2), (w-3, d-3, 1.65), WOOD, .4)
    m.block((0, 0, h-10), (w-10, d-10, 3.85), WOOD, .33)
    for a in SIDES:
        x = a*ex
        m.block((x-a*1.7, 0, 14), (2.6, 2*ey, h-25), WOOD)
        for z in (10, h-19):
            m.block((x, 0, z), (5.6, 2*ey, 6.8), WOOD)
        for y in (-ey*.48, ey*.48):
            m.block((x, y, 15), (3.3, 3.4, h-32), WOOD, .5)
        for b in SIDES:
            y = b*ey
            m.block((x, y, 0), (7.4, 7.4, 2.4), IRON, .4)
            m.block((x, y, 2.35), (6.95, 6.95, h-12), WOOD, .68)
            m.block((x, y, 7), (8.2, 8.2, 3.4), WOOD, .55)
            m.block((x, y, h-16), (8.7, 8.7, 6.2), WOOD, .55)
            for z in (13.6, h-17.6):
                _peg(m, x, y+b*3.47, z)
        m.block((0, a*ey, 9), (2*ex, 5, 6), WOOD)
        m.block((0, a*ey, h-16), (2*ex, 5, 6.15), WOOD)
    m.block((0, 0, 14.6), (2*ex, 2*ey+1.6, 3.5))
    m.block((0, ey-1.7, 17), (2*ex, 2.7, h-28))
    m.hulls.append(((0, 0, 0), (w, d, h)))


def _frame(m, x, y, z, w, h, kind):
    """A sunken panel and narrow, proud moulding on a drawer or lid."""
    m.block((x, y+1.6, z), (w, 3.4, h), WOOD)
    m.block((x, y-.16, z+2), (w-4, .65, h-4), kind, .2)
    for a in SIDES:
        m.block((x+a*(w/2-1.8), y-.4, z+.96), (1.4, .92, h-1.92), WOOD, .26)
        m.block((x, y-.4, z+h/2+a*(h/2-1.8)-.69), (w-2, .92, 1.38), WOOD, .26)


def notary_counter(m):
    """Shallow locking stamp drawers above the pigeonholes for unfinished deeds."""
    _end_frames(m)
    for z in (55, 77.45):
        m.block((0, 0, z), (141, 55, 3.25), WOOD, .43)
    m.block((0, -27.45, 80.4), (130, 3.45, 5.4), KEY, .33)
    for x in (-44, 0, 44):
        _frame(m, x, -27.25, 58.55, 43.3, 18.55, WOOD)
        _pull(m, x, -27.71, 69.1)
        for sign in SIDES:
            _peg(m, x+sign*16.9, -27.75, 68, .88, BRASS)
    m.block((-12.6, 0, 18.1), (4, 52, 37))
    for i, x in enumerate((-53.5, -27.8)):
        _frame(m, x, -26.4, 18.5, 24.87, 36, WOOD)
        m.block((x, -27.02, 24), (3.8, .96, 24), RED, .22)
        for level in (27, 45):
            _peg(m, x, -27.51, level, 1.09, BRASS)
        _pull(m, x+(1-2*i)*6, -27.1, 39.6)
    m.block((28, 0, 34.65), (78, 52, 2.6), WOOD, .36)
    m.block((28, -25.85, 35.13), (76, .7, 1.53), RED, .19)
    for x, y, z, w, d, cover, tie in (
            (10, -3.5, 18.1, 32, 40, BLUE, LINEN), (11.25, -4, 24.29, 34, 41, CLAY, LINEN),
            (44, -1, 18.1, 29, 44, BLUE, RED), (37, -3, 37.25, 41, 37, WOOD, RED),
            (35, -4.2, 43.44, 42, 40, BLUE, LINEN)):
        _folio(m, x, y, z, w, d, 6, cover, tie)
    # Capped corners frame the wear along the working edge.
    for a in SIDES:
        m.block((a*66, -31.61, 89.87), (15.1, .66, .96), RED, .13)
        m.block((a*73.36, -32.73, 91.77), (7.6, .39, 3.58), BRASS, .12)
        for x in (71.5, 75.5):
            _peg(m, a*x, -32.76, 93.56, .44, IRON)


def _chop(m, x, y, z, height):
    """Pale stone seal with two raised bands and a pierced bridge handle."""
    m.block((x, y, z), (8.5, 8.5, 1.12), RED, .17)
    m.block((x, y, z+.9), (8.18, 8.18, height-5.52), JADE, .38)
    for level in (1.5, height-5.6):
        m.block((x, y, z+level), (8.42, 8.42, .49), BRASS, .13)
    m.block((x, y, z+height-4.79), (7.65, 7.65, .69), JADE, .18)
    for a in SIDES:
        m.block((x+a*2.36, y, z+height-4.18), (1.75, 3.4, 3.06), JADE, .44)
    m.block((x, y, z+height-1.64), (6.68, 3.6, 1.64), JADE, .59)
    # One dot inset on the user's side marks the printing direction.
    _peg(m, x, y-4.12, z+height-7.1, .66, RED)


def _imprint(m, x, y, z):
    """The river guild's square mark, two banks around a stepped watercourse."""
    for a in SIDES:
        m.block((x+a*2.26, y, z), (.47, 4.98, .13), RED, .045)
        m.block((x, y+a*2.26, z), (4.12, .47, .13), RED, .045)
        m.block((x+a*1.17, y+a*.36, z), (.42, 2.7, .13), RED, .04)
        m.block((x+a*.76, y-a*.79, z), (.86, .45, .13), RED, .04)
    m.block((x, y, z), (.4, 3.57, .13), RED, .04)


def seal_tray(m):
    """Fitted tray. A signed slip sits next to the stone and its paste dish."""
    w, d, h = m.size
    m.block((0, 0, 0), (w-3.5, d-3.5, .85), WOOD, .22)
    m.block((0, 0, .7), (w, d, 1.22), WOOD, .31)
    for sign in SIDES:
        m.block((0, sign*(d/2-.87), 1.76), (w-2.4, 1.74, 1.4), WOOD, .32)
        m.block((sign*(w/2-.99), 0, 1.77), (1.98, d, 1.89), RED, .33)
        for y in (-10, 10):
            m.block((sign*(w/2-1.02), y, 1.03), (2.04, 1.08, 2.65), BRASS, .18)
    m.block((-7.9, -.3, 1.92), (31, 29.1, .64), IRON, .16)
    # Fold, lifted outer leaf and weighted lower edge.
    for z, x, w in ((2.56, -8.1, 29.4), (2.75, -7.75, 29.5)):
        m.block((x, 0, z), (w, 26, .2), LINEN, .07)
    m.block((-21.44, 0, 2.91), (1.62, 26.21, .29), CLAY, .08)
    m.block((-13.4, -10.73, 2.95), (11.4, 1.64, 1.12), BRASS, .21)
    for i in range(6):
        m.block((-16.6+3.55*i, .41, 2.946), (.116, 19.9, .079), CLAY, .025)
    _imprint(m, 3.16, -8.47, 2.947)
    _chop(m, 15.2, -7.3, 1.92, h-1.92)
    m.spin((16, 7.25, 1.92), (14.4, 14.4, 4.26),
           ((.56, 0), (.63, .13), (.62, .26), (.92, .52), (1, .95),
            (.95, 1), (.86, .95), (.76, .7), (.6, .4)), JADE, 32)
    m.spin((16, 7.25, 3.47), (12.24, 12.24, 2.22),
           ((.67, 0), (1, .92), (.9, 1), (.53, .93), (.36, .82)), RED, 32)
    m.hoop((16, 7.25, 6.04), (6.94, 6.94), .18, BRASS)
    m.hulls.append(((0, 0, 0), (w, d, 3.62)))
    m.hulls.append(((15.2, -7.3, 1.9), (8.5, 8.5, h-1.9)))
    m.hulls.append(((16, 7.25, 1.9), (14.4, 14.4, 4.32)))


def _ticket(m, x, y, z, length, lacquer):
    """A drilled identification slip on a brass pin, indexed by colour and cuts."""
    m.block((x, y-1, z-length), (5.8, .88, length), LINEN, .29)
    m.block((x, y-1.48, z-length+1.2), (5.5, .3, 2.3), lacquer, .1)
    m.cord([(x, y+.7, z-1.8), (x, y-2, z-1.8)], .59, BRASS, 10)
    for j in range(2 if lacquer == RED else 3):
        m.block((x-.98+j*.92, y-1.46, z-8), (.39, .21, 3.64-j*.6), IRON, .075)


def _roll(m, x, y, z, radius, length, paper, wrap):
    """Horizontal scroll with turned wooden ends. The exposed core points down the lane."""
    axis = [(x, y, z), (x, y+length, z)]
    m.cord(axis, radius, paper, 14)
    m.cord([(x, y-1.2, z), (x, y+.44, z)], radius*.57, WOOD, 14)
    m.cord([(x, y-2.5, z), (x, y-1.13, z)], radius*.31, BRASS, 12)
    m.cord([(x, y+4.2, z), (x, y+6.84, z)], radius+.17, wrap, 14)


def _shelf_unit(m, tiers):
    """Raised floor rails and a split back, with an overhanging, stepped cornice."""
    w, d, h = m.size
    a, b = w/2-7, d/2-7
    for sign in SIDES:
        m.block((sign*a, 0, 8.36), (3.51, 2*b-2, h-16), WOOD)
        for edge in SIDES:
            x, y = a*sign, b*edge
            m.block((x, y, 0), (7.63, 7.63, 3.65), IRON, .55)
            m.block((x, y, 3.58), (6.9, 6.9, h-10), WOOD, .75)
            m.block((x, y, 6.93), (8.1, 8.1, 4.7), WOOD)
            m.block((x, y, h-17), (7.86, 7.86, 8.33), WOOD)
        m.block((sign*a/2, b-.64, 10.1), (a, 3.4, h-17), WOOD)
        m.block((0, sign*b, 7.92), (a*2, 4.78, 6.3), WOOD)
        m.block((0, sign*b, h-17), (a*2, 4.78, 6.3), WOOD)
    m.block((0, 0, h-11), (w-10, d-10, 5.3), WOOD)
    m.block((0, 0, h-6.7), (w-4, d-4, 2.55), WOOD)
    m.block((0, 0, h-4.42), (w, d, 4.42), WOOD, .91)
    for z in tiers:
        m.block((0, 0, z-3.7), (2*a, 2*b+3.4, 3.7), WOOD)
        for sign in SIDES:
            _peg(m, a*sign, -b-3.42, z-1.85, .91)
    m.hulls.append(((0, 0, 0), (w, d, h)))


def dispatch_press(m):
    """Courier sort. Each colour on the route tags recurs on the waiting bundle."""
    _shelf_unit(m, (15, 52, 87, 132))
    for x in (-27.5, 27.5):
        _frame(m, x, -34, 15.75, 54.24, 32.1, WOOD)
        _pull(m, x, -34.61, 33.75)
        for a in SIDES:
            _peg(m, x+a*21, -34.61, 32, 1.08, BRASS)
    # One long bundle projects out of the right bay. In the slot next to
    # it the files are separated and re-tied, ready for the return trip.
    m.block((-9.75, 0, 52), (3.5, 66, 31.5), WOOD)
    for i, cover in enumerate((BLUE, CLAY, WOOD)):
        _folio(m, -33.3+i*1.6, -5+i*2, 52+i*8.16, 36, 45, 8, cover, LINEN)
    for i, cover in enumerate((BLUE, LINEN)):
        _folio(m, 24-i*1.2, -7-2*i, 52+11.17*i, 53, 52, 11, cover, RED)
    for x in (-18, 18):
        m.block((x, 0, 87), (3.65, 66, 41.3), WOOD)
    for bay, colour in enumerate((RED, IRON, BRASS)):
        x = -36.5+36.5*bay
        _ticket(m, x, -34.47, 131.85, (20.5, 16, 18)[bay], colour)
        for k in range((3, 2, 3)[bay]):
            for side in SIDES:
                if side == 1 and k == 2 and bay == 2:
                    continue
                y = -25.25+((bay+3*k+side)%5)*1.37
                small = bay == 1
                radius = 5.75 if small else 6.15
                z = 87.15+radius+k*(2*radius+.34)
                _roll(m, x+side*7.85, y, z, radius, 49, LINEN if k != 1 else CLAY, colour)
    # Inset rails following the corner of a moon window. The centre is
    # open and the documents sit behind the rim, visible from the entry.
    m.block((-29.8, 0, 132), (3.33, 66, 47.7), WOOD)
    for i, x in enumerate((-49.4, -42.6, -36.15)):
        height = (31.3, 39.4, 35.2)[i]
        m.block((x, .12+i*2.7, 132), (5.83, 48, height), (BLUE, RED, BLUE)[i], .74)
        m.block((x, -24.08+i*2.7, 132+height-14), (3.27, .56, 11.32), LINEN, .19)
    for i, colour in enumerate((BLUE, WOOD, BLUE)):
        _folio(m, 10+i*1.44, 1+i*1.9, 132+9.17*i, 55, 49, 9, colour, LINEN)
    for a in SIDES:
        x = 14+a*37
        m.block((x, -32.9, 132), (4.5, 5.8, 14), WOOD, .7)
        m.cord([(14+a*37*cos(t*pi/28), -32.9, 146+35*sin(t*pi/28))
                for t in range(15)], 2.35, WOOD, 10)
        m.cord([(14+a*37*cos(t*pi/28), -35.16, 146+35*sin(t*pi/28))
                for t in range(15)], .35, BRASS)
    m.block((0, -35.4, 184.1), (104, 2.7, 5.24), CLOUD, .24)


def docket_return(m):
    """Wide, shuttered reception case with three fall-front record trays."""
    _shelf_unit(m, (15, 65, 89, 113))
    m.block((0, 0, 15), (4.38, 49, 46.31), WOOD)
    for side in SIDES:
        x = 37.73*side
        _frame(m, x, -23.8, 15.74, 69.94, 45.04, WOOD)
        for j in range(7):
            m.block((x+7.83*(j-3), -25.7, 20.56), (3.36, 3.17, 35.57), WOOD, .51)
        m.block((x, -27.1, 32.9), (43, 2.5, 13), WOOD)
        m.block((x, -28.36, 34.5), (34, .55, 9.9), CLOUD, .2)
        _pull(m, x, -28.43, 41.46)
    # Horizontal sorting slots of different widths match the paperwork.
    for i, (shelf, divider) in enumerate(((65, 16), (89, -16))):
        m.block((divider, 0, shelf), (3.87, 48, 20.32), WOOD)
        for j in SIDES:
            cx = (-73.5+divider)*.5 if j < 0 else (73.5+divider)*.5
            width = 70-divider*j
            _folio(m, cx, -2, shelf, width*.79, 39, 6.4, BLUE if i == 1 else LINEN, RED)
            if (i, j) != (0, 1):
                _folio(m, cx-j*2.23, -1, shelf+6.57, width*.7, 34, 7.8, WOOD, LINEN)
            m.block((cx, -24.8, shelf-.28), (width-.98, 3.53, 7.78), WOOD, .52)
            m.block((cx, -26.68, shelf+1.11), (width*.69, .73, 5.09), KEY, .18)
            _peg(m, cx, -27.12, shelf+3.85, 2.27, BRASS)
    for x in (-45, -15, 15, 45):
        m.block((x, 0, 113), (3.45, 49, 26.15), WOOD)
    for i, x in enumerate((-60, -30, 0, 30, 60)):
        for j in range((1, 3, 2, 0, 3)[i]):
            _folio(m, x+.6*j, -1.8+j*2, 113+j*6.16, 22, 37, 6,
                   (CLAY, BLUE, LINEN)[(i+j)%3], LINEN if i%2 else RED)
        _ticket(m, x, -26.76, 144.82, (13.62, 18.35)[i%2], RED if i%2 else BRASS)
    m.block((0, -26.64, 144.28), (140, 3.8, 4.94), FLOWER, .24)


def _bale(m, x, y, z, w, d, h, cloth):
    """Pressed sample bundle, with reed battens and two loops of packing line."""
    # Widen the body at the middle so the cord sinks into the fold.
    rings = []
    for dz, inset in ((.28, 1.82), (1.42, .46), (h*.42, 0), (h-1.76, .33), (h-.13, 1.87)):
        a, b = w/2-inset, d/2-inset
        rings.append([(x+i, y+j, z+dz) for i, j in
                      ((-a+3, -b), (a-3, -b), (a, -b+3), (a, b-3),
                       (a-3, b), (-a+3, b), (-a, b-3), (-a, -b+3))])
    m.loft(rings, cloth)
    for side in SIDES:
        dx = side*w*.28
        m.block((x, y+side*d*.31, z+h-.28), (w-4, 2.15, .84), WOOD, .24)
        b = d/2
        m.cord([(x+dx, y+v, z+level) for v, level in
                ((-b, 3.7), (-b, h-3.4), (2-b, h-.23), (5-b, h+.59),
                 (b-5, h+.59), (b-2, h-.23), (b, h-3.4), (b, 3.7),
                 (b-2, .51), (b-5, .31), (5-b, .31), (2-b, .51), (-b, 3.7))], .49, LINEN)
    # Shipping docket tied to the right-hand loop.
    m.block((x+w*.28, y-d*.5-.51, z+h-12.3), (8, .63, 9.4), LINEN, .18)
    mark = {'TextileClampDry': 7, 'TradeClampDry': CLAY}.get(m.row['slots'][1], RED)
    m.block((x+w*.28, y-d*.5-.92, z+h-10.4), (4.62, .3, 4.62), mark, .18)


def sample_counter(m):
    """Broker's long reception counter with a forward-facing cargo sample bay."""
    _end_frames(m)
    m.block((0, 0, 65.48), (181, 58, 3.92), WOOD)
    m.block((0, -28.46, 79.93), (174.46, 5.2, 2.2), WOOD)
    for i in range(4):
        cx = 44*(i-1.5)
        _frame(m, cx, -29.31, 69.83, 43.26, 9.95, WOOD)
        _peg(m, cx, -30.1, 74.95, 1.67, BRASS)
        m.cord([(cx, -30.3, 74.95), (cx, -32, 74.95)], 1, BRASS, 12)
    m.block((20, 0, 18.1), (4.3, 55.4, 47.4), WOOD)
    # Balanced paired panels for the locked side of the counter.
    for side in SIDES:
        x = 55.33+side*16.54
        _frame(m, x, -28.84, 18.72, 32.35, 46.29, WOOD)
        m.block((x, -29.8, 22.13), (21.8, 1.3, 6.87), CLOUD, .28)
        _pull(m, x-7.5*side, -29.38, 46)
        for z in (34, 57):
            m.block((x+side*12, -29.94, z), (8.77, 1.05, 2.45), BRASS, .34)
            _peg(m, x+side*10, -30.58, z+1.27, .52, IRON)
    # One opened bale, a selection left folded, and a receipt kept apart
    # from the goods. The spare height is the reach-in space for the clerk.
    _bale(m, -56, -1.2, 18.1, 55, 48, 25, BLUE)
    _bale(m, -11, -6, 18.1, 30, 36, 30, CLAY)
    _folio(m, -57, -1.43, 43.83, 39, 39, 6, LINEN, RED)
    for j, r in enumerate((5.54, 5.07, 4.02)):
        m.hoop((10.94, -8, 18.91+j*1.57), (r, r), .81, LINEN)
    m.block((-35.17, -29.72, 18), (105, 3.97, 5.32), WOOD)
    m.block((-35.17, -31.75, 19.16), (97, .5, 2.65), KEY, .18)


def _silk(m, x, y, z, width, drop, dye, phase):
    """A strip folded over the sample rail, with selvedges and a turned hem.

    A real closed section around a curved centreline. The lower fold sways
    slightly in depth across the cloth rather than making a box-shaped end.
    """
    r = 5.31
    turns = [(y+r, z-drop*.27, -1, 0, 0)]
    turns.extend((y-r*sin(a), z+r*cos(a), sin(a), -cos(a), 0)
                 for a in (j*pi/8 for j in range(-4, 5)))
    path = turns + [(y-r, z-h*drop, 1, 0, h)
                    for h in (.16, .34, .51, .67, .82, .92, .97, 1)]
    def strip(start, end, steps, lift, thickness, tile, levels=path):
        rings = []
        for cy, cz, ny, nz, f in levels:
            ring = []
            for side in SIDES:
                for j in range(steps+1):
                    u = start+(end-start)*(j if side == -1 else steps-j)/steps
                    offset = lift+thickness*side/2
                    fold = sin(6*pi*u+phase)*f*f
                    ring.append((x+width*u, cy+offset*ny+fold*1.46,
                                 cz+offset*nz+f*f*(1.86*u+.28*fold)))
            rings.append(ring)
        # Sweep goes towards -Y then -Z. The +X cross-section tangent
        # crossed with (0,ny,nz) points back up the sweep.
        m.loft([list(reversed(ring)) for ring in rings], tile)
    strip(-.5, .5, 16, 0, .76, dye)
    for side in SIDES:
        edge = .48*side
        strip(edge-.014, edge+.014, 2, -.42, .16, LINEN if dye == 8 else BLUE)
    strip(-.5, .5, 16, -.47, .24, BLUE if dye != 8 else LINEN, path[-3:-1])


def piece_goods(m):
    """Cloth broker's standing sample frame with an uncovered parcel below."""
    w, d, h = m.size
    for sign in SIDES:
        x = sign*66
        m.block((x, 0, 0), (12.3, d, 5.1), WOOD, .93)
        for side in SIDES:
            m.block((x, side*34, 2.1), (12.61, 4.3, 3.21), IRON, .47)
        m.block((x, -1.75, 4.8), (7.57, 8.75, h-12.6), WOOD, .83)
        m.block((x, -1.75, 151), (9.9, 11.2, 8.3), WOOD, .62)
        m.block((x, -1.75, 159.21), (8.45, 9.51, 2.3), BRASS, .4)
        m.block((x, -1.75, 34), (8.23, 9.28, 3.7), WOOD, .52)
        for z in (43.5, 154.56):
            _peg(m, x, -6.61, z, 1.27, BRASS)
        # The low crossbar and two cheeks stop the cargo from sliding.
        m.block((x, -.5, 9.5), (6.3, 69, 7.6), WOOD)
        m.block((x, 1.5, 18), (4.83, 59.5, 11.75), WOOD)
    m.block((0, -1.75, 165), (w-6, 9.5, 6.8), WOOD)
    m.block((0, -1.75, h-5.14), (w, 14.1, 5.14), WOOD, .69)
    m.block((0, -6.82, 166.12), (117, .9, 4.93), 13, .24)
    m.block((0, 0, 15.82), (140, 67, 3.2), WOOD, .6)
    for y in (-26, 26):
        m.block((0, y, 9), (133, 4.76, 7.5), WOOD)
    m.block((0, 1.35, 90), (136, 4.63, 5.73), WOOD)
    m.cord([(-73, -3.5, 143), (73, -3.5, 143)], 4.97, WOOD, 20)
    for side in SIDES:
        m.cord([(side*69.45, -3.5, 143), (side*74.5, -3.5, 143)], 5.7, BRASS, 20)
    for j, (x, width, drop, dye) in enumerate(((-39, 35, 75, 9), (1, 37, 86, 8),
                                              (41, 32, 66, 11))):
        _silk(m, x, -3.5, 143, width, drop, dye, j*1.7)
    _bale(m, -32, -4, 19.02, 55, 50, 26, 4)
    _bale(m, 32, -2, 19.02, 50.12, 49, 19.15, 6)
    m.hulls.extend([((0, 0, 0), (w, d, 48)), ((0, -2, 48), (w, 32, h-48))])


def brush_stand(m):
    """Three suspended writing brushes, an ink cake and an inkstone with well."""
    w, d, h = m.size
    m.block((0, 0, 0), (w-2.2, d-2.2, .81), WOOD, .2)
    m.block((0, 0, .72), (w, d, 1.96), WOOD, .41)
    for side in SIDES:
        x = side*12.4
        m.block((x, 7.65, 2.58), (4.5, 8.4, 2.9), WOOD, .43)
        m.block((x, 7.65, 4.48), (2.92, 3.52, h-7.18), WOOD, .25)
        for level in (5.5, 36.24):
            m.block((x, 7.65, level), (3.45, 4, 1.26), BRASS, .16)
        m.block((x, 7.65, 39), (3.42, 4.47, 3.22), RED, .41)
    m.block((0, 7.65, 37.7), (32.7, 3.91, 2.72), WOOD, .39)
    m.block((0, 7.65, 40.21), (21.51, 3.2, h-40.21), WOOD, .39)
    m.block((0, 5.93, 40.56), (18.53, .42, 2.15), FLOWER, .13)
    for i, x in enumerate((-6.7, -.8, 5.8)):
        z = (9.11, 6.24, 11.68)[i]
        m.cord([(x, 6.75, 39), (x, 2.68, 39)], .62, BRASS, 10)
        m.cord([(x-.38, 3.64, 33.9), (x-1.12, 3.64, 37.6),
                (x-.77, 3.64, 39.52), (x, 3.64, 39.85),
                (x+.77, 3.64, 39.52), (x+1.12, 3.64, 37.6),
                (x+.38, 3.64, 33.9)], .215, RED)
        m.spin((x, 3.64, z), (2.23, 2.23, 4.67),
               ((.043, 0), (.37, .26), (.85, .57), (1, .92), (.92, 1)), IRON, 14)
        m.spin((x, 3.64, z+4.36), (2.54, 2.54, 2.03), DISK, BRASS, 14)
        m.spin((x, 3.64, z+6.16), (2.1, 2.1, 28.08-z), DISK, (CLAY, WOOD, JADE)[i], 14)
        for level in (z+7.19, 32.03):
            m.spin((x, 3.64, level), (2.25, 2.25, .55), DISK, IRON, 14)
    m.spin((-5.47, -6, 2.68), (18.5, 11.16, 2.6),
           ((.86, 0), (1, .13), (.99, .87), (.91, 1), (.83, .94), (.69, .53), (.57, .48)), IRON, 28)
    m.spin((-5.47, -6, 3.9), (12.45, 7.4, .3), DISK, IRON, 28)
    m.block((9.54, -6, 2.68), (6.1, 11.1, 1.52), RED, .17)
    m.block((9.54, -6, 4.14), (3.97, 9.3, 2.01), IRON, .2)
    m.block((9.54, -6, 6.1), (1.15, 6.8, .38), BRASS, .14)
    m.hulls.extend([((0, 0, 0), (w, d, 6.48)), ((0, 7.1, 5.8), (w, 10, h-5.8))])


def freight_scale(m):
    """A suspended river steelyard, loaded at the short end of its graduated arm."""
    w, d, h = m.size
    for sign in SIDES:
        x = sign*74
        m.block((x, 0, 0), (17.5, d, 6.8), WOOD, .95)
        m.block((x, 0, 6.24), (14.33, d-8, 5.83), WOOD, .85)
        m.block((x, -4, 9.56), (9.45, 10.7, h-19.5), WOOD, .76)
        for side in SIDES:
            m.block((x, side*34.57, .54), (17.79, 3.93, 6.36), IRON, .62)
            m.cord([(x, -4+side*3.2, 49), (x, side*31, 10.5)], 3.13, WOOD)
        for z in (13, 46, 169, 181):
            m.block((x, -4, z), (10.21, 11.74, 3.54), BRASS if z in (13, 181) else IRON)
            _peg(m, x, -9.84, z+1.77, .92, PEG)
        # Haunched braces hold the projecting head beam at either end.
        m.cord([(x, -3.85, 163), (x-sign*6, -3.85, 174),
                (x-sign*15, -3.85, 181), (x-sign*29, -3.85, 187)], 3.28, WOOD, 10)
        m.block((0, sign*25, 12), (148, 5.7, 8.71), WOOD, .64)
    m.block((0, 0, 19.63), (159.51, 61.2, 4.58), WOOD, .8)
    m.block((0, -4, h-14.46), (w-5.52, 12, 10.21), WOOD, .7)
    m.block((0, -4, h-5.73), (w, 16.17, 5.73), WOOD, .93)
    for sign in SIDES:
        m.block((sign*78.21, -4, 184.69), (3.3, 12.58, 7.21), IRON, .37)
        m.block((sign*39.44, -10.23, 185.41), (50.6, .8, 5.96), CLOUD, .19)
    # Hanger through the fixed bearing, and a sliding rider on the long side.
    m.block((-12, -4, 181.6), (12.4, 13.4, 9.2), RED, .56)
    m.cord([(-12, -4, 162), (-12, -4, 182.15)], 1.68, BRASS, 12)
    m.hoop((-12, -4, 156), (5.68, 8.4), 1.26, BRASS, True)
    m.cord([(-55, -4, 148), (64, -4, 148)], 3.34, WOOD, 16)
    for x in (-55.1, 64):
        m.cord([(x-1.87, -4, 148), (x+1.87, -4, 148)], 4.18, BRASS, 16)
    for j in range(20):
        x = -3.5+3.29*j
        height = 4.91 if j % 5 == 0 else 2.65
        m.block((x, -7.01, 149.51-height), (.52, .85, height), LINEN, .14)
    for x, z in ((-37, 138), (44, 129)):
        m.cord([(x, -4+4.82*cos(i*pi/12), 148+4.82*sin(i*pi/12))
                for i in range(25)], .82, IRON)
        m.cord([(x-1.6, -4, 148), (x+1.6, -4, 148)], 4.31, BRASS, 18)
        m.cord([(x, -4, 146), (x, -4, z)], 1, IRON)
        m.hoop((x, -4, z-3.68), (3.14, 4.32), .92, BRASS, True)
    # Three individually attached suspension lines for the shallow bronze pan.
    for i in range(3):
        a = 2*pi*i/3+pi/2
        u, v = -37+28.4*cos(a), -4+28.4*sin(a)
        m.cord([(-37, -4, 130.58), (u, v, 79.06)], .6, LINEN)
        m.spin((u, v, 77.65), (3.71, 3.71, 3.39), DISK, BRASS, 12)
    m.spin((-37, -4, 67), (60, 60, 12),
           ((.63, 0), (.78, .21), (.97, .77), (1, .94), (.99, 1),
            (.94, 1), (.92, .79), (.77, .33), (.68, .24)), BRASS, 40)
    m.hoop((-37, -4, 78.75), (29.5, 29.5), .63, BRASS)
    _bale(m, -37, -4, 69.86, 26.8, 21.4, 16, BLUE)
    # Fluted iron weight, cap and foot. The opposite tray carries the spares.
    m.spin((44, -4, 91.15), (22, 22, 31),
           ((.7, 0), (.89, .09), (1, .59), (.9, .7), (.5, .83), (.44, 1)),
           IRON, 32, .052)
    m.spin((44, -4, 118.53), (11.82, 11.82, 3.65), DISK, BRASS)
    m.hoop((44, -4, 94.41), (9.64, 9.64), .77, BRASS)
    for x, y, size in ((12, 11, 21), (39, 9, 25.4), (42, -15, 16.14)):
        m.spin((x, y, 24.21), (size, size, size),
               ((.77, 0), (1, .08), (.81, .58), (.57, .69), (.42, .78), (.36, 1)), IRON, 20)
        m.spin((x, y, 24.21+size*.78), (size*.51, size*.51, 2.65), DISK, BRASS, 20)
    m.hulls.append(((0, 0, 0), (w, d, h)))


def dispatch_case(m):
    """Low wall case. Lift handles sit below the ledge to leave room for packing."""
    w, d, h = m.size
    for x in (-68, 0, 68):
        # Three bearers keep the two loaded pigeonholes clear of the boards.
        for a in SIDES:
            y = a*23
            m.block((x, y, 0), (10, 10, 2.45), IRON, .35)
            m.block((x, y, 2.4), (9.4, 9.4, 5.7), WOOD, .44)
            m.block((x, y, 6.6), (12.5, 12.5, 2.2), WOOD, .59)
        m.block((x, 0, 5.65), (8, 46, 3.4), WOOD, .27)
    m.block((0, 0, 8.5), (w-2, d-3, 4.7), WOOD, .76)
    m.block((0, 0, 13), (w-7, d-8, 2.95), IRON, .39)
    m.block((0, 26, 15), (w-13, 3.6, 42))
    for a in SIDES:
        x = a*71
        for z in (16, 29, 42):
            m.block((x, 0, z), (4.64, 55.32, 12.9), WOOD, .35)
        for y in (-25, 25):
            m.block((x, y, 15.28), (6.6, 6.6, 42.15), WOOD, .55)
            m.block((x+a*2.8, y, 15.6), (1.35, 6.95, 41.5), IRON, .35)
            if y < 0:
                for z in (17, 48):
                    m.block((x-a*2.1, -28.29, z), (11.1, 1.42, 5.75), BRASS, .42)
                    for b in SIDES:
                        _peg(m, x-a*2.1+b*3.32, -29, z+2.8, .62, IRON)
        # Cast ring on the end of the case, well below the overhanging lid.
        for y in (-6, 6):
            m.block((a*73.5, y, 36.75), (3.4, 2.8, 3.55), BRASS, .56)
        m.cord([(a*x1, y, z) for x1, y, z in
                ((74, -6, 38), (76, -6, 37), (76, -5.75, 29),
                 (76, -4.1, 27.44), (76, 4.1, 27.44), (76, 5.75, 29),
                 (76, 6, 37), (74, 6, 38))], .84, IRON, 10)
        # A split delivery slip trapped under a small metal keeper.
        _frame(m, a*34.7, -26.65, 16.25, 65.35, 37.65, WOOD)
        m.block((a*34.7, -27.37, 46), (55, .66, 4.24), CLOUD, .19)
        m.block((a*34.7, -27.87, 21), (54, .85, 2.34), RED, .16)
        _pull(m, a*8.65, -27.55, 38.2)
        x = a*50.42
        for b, dye in ((-1, LINEN), (1, BLUE if a == -1 else CLAY)):
            m.block((x+b*1.9, -27.31, 30+b*.75), (3.72, .52, 11.51), dye, .17)
        m.block((x, -27.72, 38.55), (11.43, .83, 1.48), BRASS, .22)
        for b in SIDES:
            _peg(m, x+b*4.63, -28.1, 39.29, .4, IRON)
    m.block((0, -24, 15.93), (4.22, 5.22, 38.28), WOOD, .56)
    m.block((0, 0, h-8), (w-4, d-5, 3.68), WOOD, .44)
    m.block((0, 0, h-4.6), (w, d, 4.6), WOOD, .84)
    m.hulls.append(((0, 0, 0), (w, d, h)))


PIECES = (notary_counter, seal_tray, dispatch_press, sample_counter, piece_goods,
          docket_return, brush_stand, freight_scale, dispatch_case)
