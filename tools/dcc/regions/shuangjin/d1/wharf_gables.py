"""Flush fire walls at the D1 warehouses. Dimensions in cm from the lot line."""

from math import cos, sin, tau

from build_shuangjin_kits import DRY, LIME, STONE, TILE, WOOD, workshop_stone


def _inlay(m, material, outline, face, back):
    """Convex piece, counterclockwise in the XZ plane as seen from the street."""
    n = len(outline)
    points = [(x, y, z) for y in (face, back) for x, z in outline]
    faces = [tuple(range(n)), tuple(reversed(range(n, 2*n)))]
    for i in range(n):
        j = (i+1) % n
        faces.append((i, i+n, j+n, j))
    m.solid(material, points, faces)


def _sampan(m, hand):
    """A battened sail and a low hull picked out in lime on fired clay."""
    def piece(material, outline, front=2.4):
        if hand < 0:
            outline = [(-x, z) for x, z in reversed(outline)]
        _inlay(m, material, outline, front, 6)

    # Leave the dark bed showing between the sailcloth panels and at
    # the foot of the mast. Bring the yard and pennant forward.
    m.box(WOOD, -9*hand, 3.6, -20, 4, 5.2, 76)
    piece(LIME, [(-7, 47), (9, 56), (-7, 52)], 1.45)
    edge = (33, 39, 39, 34, 25, 12)
    for j in range(5):
        z = -10 + j*11
        piece(LIME, [(-5, z), (edge[j], z+1),
                     (edge[j+1], z+9), (-5, z+9)])
    piece(LIME, [(-41, -9), (-14, -10), (-14, 34)])
    piece(WOOD, [(-38, -29), (31, -29), (53, -12), (-57, -14)], 1.8)
    piece(LIME, [(-39, -23), (33, -23), (40, -19), (-44, -19)], 1.05)
    # Broken wakes. Each line has a raised leading tip and a short return.
    for i, z in enumerate((-37, -46)):
        for x in range(-32+8*i, 37, 26):
            piece(STONE, [(x-11, z-1), (x+8, z-1),
                          (x+12, z+3), (x-6, z+2)], 2.8+i*.23)


def _block(m):
    """A double-sheave block suspended in a fork with the haul line below."""
    for sign in (-1, 1):
        x = sign*24
        m.beam(STONE, (sign*3, 4, 52), (x, 4, 19), 3.3, 6)
        m.beam(STONE, (x, 4, 19), (x, 4, -19), 4.2, 5.6)
        m.beam(STONE, (x, 4, -17), (sign*4, 4, -46), 3.4, 6)
        for i in range(3):
            m.box(WOOD, sign*(34+i*5), 4.7, -18+7*i, 3, 3.6, 36-14*i)
    for z in (-18.5, 18.5):
        m.turned(WOOD, 0, 6, z, [(17.5, 0), (17.5, 3), (16, 3.6)], 24, True)
        m.turned(LIME, 0, 3.3, z, [(14, 0), (13, 1.7)], 24, True)
        m.turned(TILE, 0, 2.6, z, [(8, 0), (7, 1.9)], 12, True)
    for z in (-48, 50):
        m.turned(STONE, 0, 5.9, z, [(9, 0), (8, 3.7)], 16, True)
        m.turned(TILE, 0, 3, z, [(5, 0), (5, 1.85)], 14, True)


def _roundel(m, x, ship, hand):
    with m.at(x=x, z=183):
        # The continuous lime wall is behind the relief. The two steps
        # of the rim frame a dark tile bed, with eight proud fixings.
        profile = [(81, 11), (81, 4.6), (78, 2.8), (70, 2.8),
                   (68, 4), (66, 2.2), (64, 2.2), (64, 11)]
        ring = [(r*cos(tau*i/48), y, r*sin(tau*i/48))
                for r, y in profile for i in range(48)]
        faces = []
        for i in range(len(ring)):
            j = i+1 if i%48 < 47 else i-47
            faces.append((i, j, (j+48)%len(ring), (i+48)%len(ring)))
        m.solid(WOOD, ring, faces, finishes={i: STONE for i in range(4*48, 7*48)})
        m.turned(TILE, 0, 10.6, 0, [(65, 0), (65, 5.4)], 48, True)
        for i in range(8):
            a = tau*i/8
            m.turned(TILE, 74*cos(a), 4.4, 74*sin(a),
                     [(3.1, 0), (3.1, 2.8), (2.3, 3.65)], 10, True)
        if ship:
            _sampan(m, hand)
        else:
            _block(m)


def _grille(m, x, z, span, vertical):
    """Blind tiled opening. The plaster lining continues across the back."""
    h = 74 if vertical else 58
    m.box(TILE, x, 8.6, z-h/2, span, 5.7, h)
    for sign in (-1, 1):
        m.box(WOOD, x+sign*(span/2+3.5), 6.2, z-h/2, 7, 9.8, h)
        m.box(STONE, x, 6.25, z+sign*(h/2+5)-5, span+27, 10.5, 10)
        m.box(TILE, x, 5.5, z+sign*(h/2+11)-1, span+21, 9.6, 2)
    if vertical:
        count = int(span/14)
        for i in range(count):
            u = x+span*((i+.5)/count-.5)
            m.box(WOOD, u, 5, z-h/2, 5.7, 6.75, h)
            m.box(STONE, u, 3.35, z+(1 if i%2 else -1)*19-2.5, 8, 5.45, 5)
    else:
        for i in range(-2, 3):
            m.box(WOOD, x, 4.5, z+i*11-3, span, 5.7, 6)
        for sign in (-1, 1):
            m.box(WOOD, x+sign*.26*span, 3.8, z-h/2, 6, 5.9, h)


def _frame(m, half, posts, upper):
    m.box(LIME, 0, 14, 43, 2*half, 8, 291)
    m.box(WOOD, 0, 7.25, 43, 2*half-1, 11.5, 12)
    m.box(WOOD, 0, 7.6, 319, 2*half-1, 11.6, 15)
    for x in posts:
        m.box(WOOD, x, 6.3, 55, 16, 10.2, 264)
        m.box(STONE, x, 6, 49, 22, 10.8, 20 if not upper else 12)
        m.box(WOOD, x, 6.2, 299, 28, 10.9, 20)
        m.turned(TILE, x, 2.9, 309, [(5, 0), (4.5, 2.2), (3.1, 2.55)], 10, True)
        for sign in (-1, 1):
            if abs(x+sign*57) > half:
                continue
            m.beam(WOOD, (x, 7, 264), (x+sign*55, 7, 319), 8, 10)
            m.box(WOOD, x+sign*23, 6.7, 287, 6, 8.6, 32)
            m.box(WOOD, x+sign*26, 6.8, 305, 32, 8.2, 5)


def party_wall(m, half, depth, level, side):
    """Replace stacked full-height skins with one lining per course.

    Each repair fits between the original lot line and the old room-side
    face. Keep both collision volumes and the uninterrupted stair returns.
    The inter-storey timber belongs to the lower wall and spans the joint.
    """
    ship = m.stem == 'SM_Kit_D1_04'
    hand = 1 if side == 1 else -1
    middle = (14 if ship else 57)*hand
    bay = 148 if ship else 132
    posts = (-half+15, middle-bay, middle+bay, half-15)
    with m.at(y=-depth):
        m.hull(0, 9, -12, 2*half, 18, 377)
        m.hull(0, 10, -26, 2*half, 20, 69)
        _frame(m, half, posts, level)
        if level:
            m.box(WOOD, 0, 13.5, 334, 2*half, 13, 16)
            m.box(TILE, 0, 5, 334, 2*half-2, 9, 8)
            # A wider centre grille on the narrower depot. Two shorter
            # bays leave room for a broad unbroken lime field on the loft.
            if ship:
                for a, b in ((posts[0], posts[1]), (posts[2], posts[3])):
                    _grille(m, (a+b)/2, 203, 130, True)
            else:
                _grille(m, middle, 205, 188, False)
            return

        m.box(STONE, 0, 14.5, -26, 2*half, 11, 69)
        with m.at(y=3.45, z=21.5):
            # Reuse the individually mapped coping stones from the quay.
            for i in range(14):
                a = half*(i/7-1)
                workshop_stone(m, a+.3, a+half/7-.3, True, i+(3 if ship else 0))
        # Fit the lower end of the shopfront apron into a timber boot.
        toe = -hand*(half-58)
        m.box(WOOD, toe, 6.25, 55, 64, 10, 50)
        m.box(STONE, toe, 5, 97, 65, 8.8, 8)
        for u in (-20, 20):
            m.turned(TILE, toe+u, 3.5, 77, [(4, 0), (3.6, 3.2)], 10, True)
        m.box(WOOD, 0, 13.8, 334, 2*half, 12.4, 69)
        m.box(WOOD, 0, 6.4, 334, 2*half-1, 10.8, 10)
        # Return the dry floor edge across the hidden stair opening.
        m.box(DRY, 0, 5.5, 344, 2*half-.8, 10.4, 16)
        m.box(TILE, 0, 6, 360, 2*half-1, 11, 7)
        m.box(WOOD, 0, 6.3, 393, 2*half-1, 10, 10)
        for a, b in zip(posts, posts[1:]):
            m.box(STONE, (a+b)/2, 7.1, 367, b-a-17, 6.6, 26)
        for x in posts:
            m.box(WOOD, x, 6, 367, 16, 10.5, 26)
            m.turned(TILE, x, 2.5, 380, [(4, 0), (4, 1.7), (3, 2.15)], 10, True)
        _roundel(m, middle, ship, hand)
