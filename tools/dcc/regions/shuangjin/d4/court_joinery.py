"""Framed lantern screens and shop joinery in Shuangjin's north court.

All dimensions are cm. In each wall frame the outer face looks down -Y.
The visible opening is cut through the lime panel on both sides.
"""

import math


WOOD = 'TimberWrap'
DRY = 'TimberWrapDry'
LIME = 'PlasterWrap'
TILE = 'RoofTileWrap'
STONE = 'StoneWrap'


def _pane(m, x, z, radius, angles):
    """One stretched paper leaf, with a continuous atlas crop across the ribs."""
    count = len(angles)
    points = [(x+radius*math.cos(a), y, z+radius*math.sin(a))
              for y in (.7, -.7) for a in angles]
    faces = [tuple(reversed(range(count))), tuple(range(count, 2*count))]
    # The screen has 16 translucent strips. Trim to 12 on the press-room
    # window and eight on each of the two smaller octagonal lights.
    scale = (.375 if count > 8 else .25)/radius
    charts = {i: [(.5+(points[j][0]-x)*scale, .5+(points[j][2]-z)*.451/radius)
                  for j in face] for i, face in enumerate(faces)}
    faces.extend((i, (i+1) % count, (i+1) % count+count, i+count) for i in range(count))
    m.solid(WOOD, points, faces, finishes={0: 'LatticeClamp', 1: 'LatticeClamp'}, charts=charts)


def _light(m, x, z, half, radius, sides):
    """Mitre the reveal into the square field. Neither face is a decal."""
    angles = [math.tau*i/sides for i in range(sides)]
    _pane(m, x, z, radius-2, angles)
    for a, b in zip(angles, angles[1:]+angles[:1]):
        def point(t, r, y):
            u, v = math.cos(t), math.sin(t)
            if r is None:
                r = half / max(abs(u), abs(v))
            return x+r*u, y, z+r*v
        def band(mat, lo, hi, y0, y1):
            m.solid(mat, [point(t, r, y) for y in (y1, y0)
                          for t, r in ((a, lo), (a, hi), (b, hi), (b, lo))])
        band(LIME, radius+3, None, -6, 6)
        band(WOOD, radius-5, radius+5, -11, 11)
        for side in (-1, 1):
            y0, y1 = sorted((side*10, side*13))
            band(DRY, radius-5.9, radius-2, y0, y1)
            y0, y1 = sorted((side*10, side*12.5))
            band(STONE, radius+1.5, radius+5.5, y0, y1)
    m.hull(x, 0, z-half, 2*half, 15, 2*half)


def _press(m, width):
    half, centre, r = 130, 179, 109
    _light(m, 0, centre, half, r, 40)
    for sign in (-1, 1):
        # Pier, open fret and two rails frame the great wheel. Narrow
        # repeated cuts echo the bamboo skeletons inside the workshop.
        span = width/2-half
        x = sign*(half+span/2)
        m.box(WOOD, sign*half, 0, 23, 14, 23, 312)
        m.box(WOOD, sign*(width/2-7), 0, 23, 14, 21, 312)
        m.box(LIME, x, 0, 23, span, 12, 299)
        for y in (-8, 8):
            for v in (58, 81, 267, 291):
                m.box(DRY, x, y, v, span-12, 7, 6)
            for u in (-.33, .33):
                m.box(WOOD, x+span*u, y, 87, 5, 7, 180)
            for j in range(3):
                w = (j-1)*52 + 176
                for i in (-1, 1):
                    for k in (-1, 1):
                        m.beam(WOOD, (x, y, w+i*27), (x+k*span*.326, y, w), 4, 4)
        m.hull(x, 0, 23, span, 18, 300)
    for bottom, height in ((23, 26), (308, 17)):
        m.box(WOOD, 0, 0, bottom, 2*half, 20, height, hit=True)

    for hand in (-1, 1):
        y = hand*4
        # Bow the cane ribs between the two collars. Ribs stop inside the
        # timber rebate. The paper and both sets of braces share a centre.
        for i in range(-4, 5):
            def knot(t):
                u = i*(19.9 - 4.3*t*t)
                return u, y, centre+t*math.sqrt((r-2)**2-(i*15.6)**2)
            for j in range(-4, 4):
                m.beam(DRY, knot(j/4), knot((j+1)/4), 3.3, 3.8)
        for s in (-1, 1):
            for h in (65, 74):
                m.box(WOOD, 0, hand*6, centre+s*h-2, 2*math.sqrt((r-2)**2-h*h), 6, 4)
        for a, b in ((48, 59), (34, 45)):
            for s in (-1, 1):
                for t in (-1, 1):
                    m.beam(WOOD, (0, hand*8, centre+b*s), (a*t, hand*8, centre), 5, 4)
    m.turned(DRY, 0, 13, centre, [(8, 0), (12, 2), (13, 4), (13, 22), (12, 24), (8, 26)], 12, True)


def _kitchen(m, width):
    # The clamped light sheet belongs to the lower sash. Three angled
    # wooden baffles protect an actual vent beneath the head of each bay.
    for x in (-137, 137):
        _light(m, x, 172, 104, 88, 8)
        m.box(LIME, x, 0, 22, 208, 12, 46, hit=True)
        m.box(WOOD, x, 0, 33, 210, 20, 9)
        m.box(WOOD, x, 0, 62, 209, 18, 9)
        m.box(WOOD, x, 0, 274, 209, 23, 9)
        for h in (287, 300, 313):
            # Project down towards the street, finishing under the tiled
            # eave. Width is measured perpendicular to the rake.
            m.beam(DRY, (x, -14, h-5), (x, 10, h+5), 202, 4)
        for u in (-103, -51, 51, 103):
            m.box(WOOD, x+u, -1, 281, 6, 18, 46)
        m.hull(x, 0, 274, 208, 22, 53)
        for k in range(-2, 3):
            u = 21*k
            h = min(78, 85-abs(u)*.414)
            for hand in (-1, 1):
                m.box(WOOD, x+u, hand*3, 172-h, 4, 5, 2*h)
        for hand in (-1, 1):
            for h in (-42, -34, 34, 42):
                m.box(DRY, x, hand*6, 170+h, 130, 6, 4)
            for u in (-22, 22):
                for a in (-1, 1):
                    for b in (-1, 1):
                        m.beam(DRY, (x+u, hand*8, 172+a*35), (x+u+b*22, hand*8, 172), 5, 4)
        for sign in (-1, 1):
            m.box(WOOD, x+sign*109, 0, 22, 13, 24, 306)
    for a, b in ((-width/2, -250), (-25, 25), (250, width/2)):
        x = (a+b)/2
        m.box(LIME, x, 0, 23, b-a+1, 13, 304, hit=True)
        m.box(WOOD, x, 0, 23, 16, 20, 305)
        for y in (-9, 9):
            for z in (65, 84, 133, 213, 261, 277):
                m.box(DRY, x, y, z, b-a, 7, 5)


def street_wall(m, width):
    """The last wall visible down the lane, with no projecting shutters."""
    m.box(STONE, 0, 0, -35, width, 20, 60, hit=True)
    m.box(WOOD, 0, 0, 17, width+2, 26, 15)
    m.box(DRY, 0, 0, 317, width, 21, 39, hit=True)
    if m.stem=='SM_Kit_D4_13':
        _press(m, width)
    else:
        _kitchen(m, width)
    for sign in (-1, 1):
        m.box(WOOD, sign*(width/2-6), 0, 12, 18, 25, 329, hit=True)
        for y in (-13, 13):
            m.box(DRY, sign*(width/2-6), y, 21, 6, 5, 306)
    for y in (-14, 14):
        for z in (19, 318):
            m.box(DRY, 0, y, z, width+3, 6, 6)
    m.box(LIME, 0, 0, 330, width, 14, 30)


def steam_hood(m):
    """Vented ceramic flue above the rear oven, lower than the main ridge."""
    with m.at(48, 212, 0):
        m.box(STONE, 0, 0, 378, 69, 56, 91, hit=True)
        for z, w, d, h in ((424, 84, 68, 10), (445, 74, 60, 6), (460, 81, 65, 8)):
            m.box(TILE, 0, 0, z, w, d, h)
        for side in (-1, 1):
            for hand in (-1, 1):
                m.box(STONE, side*29, hand*24, 465, 12, 12, 34)
        m.box(TILE, 0, 0, 465, 21, 22, 39)
        m.box(STONE, 0, 0, 491, 75, 64, 10)
        for side in (-1, 1):
            m.beam(TILE, (0, 0, 515), (0, side*41, 498), 94, 7)
            for j in range(-3, 4):
                m.beam(TILE, (j*14, 0, 519), (j*14, side*41, 502), 6, 5)
        m.box(TILE, 0, 0, 515, 100, 10, 9)
        m.hull(0, 0, 466, 76, 66, 51)


def _handrail(m, span, count, pattern):
    """Mortised gallery guard. One solid rail envelope, no ladder collision."""
    m.hull(0, 0, 0, span+8, 10, 106)
    for z, w, h in ((9, 9, 8), (76, 7, 6), (96, 11, 9)):
        m.box(WOOD, 0, 0, z, span, w, h)
    pitch = span/count
    for i in range(count+1):
        u = pitch*(i-count/2)
        m.box(WOOD, u, 0, -1, 10, 10, 108)
        m.box(DRY, u, 0, 91, 13, 12, 5)
        m.turned(WOOD, u, 0, 104, [(5, 0), (6.7, 5), (4.5, 8), (2.8, 12)], 8)
    for i in range(count):
        x = pitch*(i-(count-1)/2)
        m.box('tenon', x, -4, 81, 13, 4, 16)
        for s in (-1, 1):
            m.box(DRY, x+s*pitch*.33, 0, 16, 5, 6, 62)
            m.box(DRY, x+s*pitch*.28, 0, 82, 4, 5, 14)
        if pattern=='leaf':
            for j in range(-2, 3):
                m.beam(WOOD, (x+5*j, 0, 13), (x+j*pitch*.14, 0, 78), 5, 4)
            m.box(DRY, x, 0, 28, pitch*.65, 6, 6)
        elif pattern=='scroll':
            for s in (-1, 1):
                u = x+s*pitch*.155
                m.box(WOOD, u, 0, 16, 4.8, 6, 60)
                m.box(DRY, x+s*pitch*.24, 0, 43, pitch*.2, 5, 5)
                for z in (29, 59):
                    m.box(DRY, x, 0, z, pitch*.34, 5, 5)
        else:
            for a in (-1, 1):
                for b in (-1, 1):
                    m.beam(WOOD, (x, 0, 46+a*31), (x+b*pitch*.33, 0, 46), 5, 5)
            m.box(WOOD, x, 0, 16, 4, 4, 60)


def _shade(m, x, y, top, width, rows):
    """Split cane on a pair of cloth bindings, partly rolled from below."""
    height = 5*rows
    base = top-height
    for i in range(rows):
        m.box(DRY if i%6 else WOOD, x, y, base+i*5, width, 2.7, 4.65)
    for hand in (-1, 1):
        u = x+hand*(width*.32)
        m.box(WOOD, u, y, base, 3.1, 4.8, height+8)
        m.box(WOOD, u, y, base-7, 5, 15, 15)
        m.box(DRY, u, y-7.4, base-4, 6, 2, 7)
        m.box(WOOD, u, y, top-2, 7, 9, 11)
    m.box(WOOD, x, y, top-1, width+7, 10, 7)
    with m.at(x-width/2-4, y, base, math.pi/2):
        m.turned(DRY, 0, 0, 0, [(3.5, 0), (6.5, 4), (6.5, width+4), (3.5, width+8)], 12, True)


def cooling_tray(m):
    """The sweet shop's slatted counter projects through the serving window."""
    # The aperture looks out along -Y. Keep both braces behind the posts
    # and the board ends clear of the double gate. Working level +104.
    for hand in (-1, 1):
        u = hand*41
        m.box(WOOD, u, -5, 39, 8, 14, 58)
        m.beam(WOOD, (u, -7, 46), (u, -87, 94), 7, 7)
        m.box(WOOD, u, -51, 88, 9, 114, 9)
        m.box(DRY, u, -105, 89, 5, 10, 6)
    m.box(WOOD, 0, -49, 96, 98, 110, 5)
    for i in range(-10, 11):
        m.box(DRY, i*4.6, -49, 100, 4.35, 110, 4)
    for hand in (-1, 1):
        m.box(WOOD, 0, -49+hand*54, 97, 99, 5, 10)
    m.box('key', 0, -106, 97, 61, 2, 9)
    m.hull(0, -49, 90, 98, 110, 14)


def party_wall(m, half, level):
    """Flush masonry and a recessed frieze on the painter's two blind walls."""
    m.box(STONE, 0, 10, -26, 2*half, 20, 69, hit=True)
    m.box(LIME, 0, 11, 36, 2*half, 14, 329, hit=True)
    m.box(WOOD, 0, 10, 334, 2*half, 20, 26)
    for z, h in ((39, 10), (63, 4), (279, 8), (327, 9)):
        m.box(WOOD if h>6 else STONE, 0, 3, z, 2*half-4, 6, h)
    span = (2*half-20)/4
    for i in range(-2, 3):
        x = i*span
        m.box(WOOD, x, 4, 43, 14, 7, 296)
        m.box(STONE, x, 4, 43, 18, 8, 27)
    # The clerestory pattern turns towards the covered crossing.
    for j in range(4):
        x = (j-1.5)*span
        for k in range(-3, 4):
            u = x+k*span/8
            if level:
                for hand in (-1, 1):
                    m.beam(WOOD, (u, 3, 283), (u+hand*span/16, 3, 306), 4, 4)
                    m.beam(WOOD, (u, 3, 331), (u+hand*span/16, 3, 306), 4, 4)
            else:
                m.box(WOOD, u, 3, 286, 6, 4, 42)
        if not level:
            m.box(WOOD, x, 3, 298, span-12, 5, 6)


def _bamboo(m, x, base, height, index):
    """A dark bamboo sprig in shallow relief on the exposed paper face."""
    hand = -1 if index==1 else 1

    def blade(a, b, bulge):
        dx, dz = b[0]-a[0], b[1]-a[1]
        r = bulge/math.hypot(dx, dz)
        points = [a, (a[0]+.36*dx+r*dz, a[1]+.36*dz-r*dx),
                  b, (a[0]+.55*dx-r*dz, a[1]+.55*dz+r*dx)]
        m.solid(WOOD, [(x+u, y, base+v) for y in (-20.8, -21.35) for u, v in points])

    def stem(a, b, width):
        m.beam(WOOD, (x+a[0], -21, base+a[1]), (x+b[0], -21, base+b[1]), .9, width)

    foot = (-10*hand, 5)
    for j in range(3):
        s = hand if (index+j)%2 else -hand
        joint = ((5*j-6)*hand, (.27+.21*j)*height)
        stem(foot, joint, 2.2-j*.4)
        stem((joint[0]-1.6, joint[1]), (joint[0]+1.6, joint[1]), 1.6)
        u, v = joint[0]+5*s, joint[1]+5
        stem(joint, (u, v), 1.2)
        for a, b in ((1, 14), (8, 10), (10, 1), (8, -8)):
            blade((u, v), (u+a*s, v+b), 1.7)
        foot = joint
    blade(foot, (9*hand, height-3), 1.15)


def gallery(m, half):
    """The writing rooms face opposite ways across the canopy."""
    tower = m.stem=='SM_Kit_D4_12'
    study = tower and m.frame[2]<500
    with m.at(y=-38):
        _handrail(m, 2*half-25, 7 if tower else 5, 'scroll' if study else 'kite')
    if tower:
        # The high window is shaded on the uphill side. In the study the
        # short blind stops well above the three staggered drying sheets.
        _shade(m, 240 if study else -251, -25, 325, 180, 9 if study else 27)
        if study:
            m.box(WOOD, -243, -14, 215, 217, 8, 8)
            for i, drop in enumerate((28, 7, 33)):
                u = -243+(i-1)*65
                m.box(WOOD, u, -14, 210, 4, 5, 125)
                m.box(WOOD, u, -14, 211, 60, 12, 10)
                # Stay between ribs on the stretched paper. Attach the
                # end stops and the cut bamboo sprig to its face.
                m.box(DRY, u, -20, 148-drop, 47, 2, 66+drop,
                      finishes={2: ('LatticeClamp', .451, .13, .488, .87),
                                4: ('LatticeClamp', .451, .13, .488, .87)})
                m.box(DRY, u, -20, 146-drop, 55, 5, 5)
                _bamboo(m, u, 148-drop, 66+drop, i)
    else:
        _shade(m, -182, -25, 326, 91, 17)
        _shade(m, 182, -25, 326, 91, 6)


def veranda(m, half):
    """Screen the tea room from late sun. Hang lamp frames in the other well."""
    tea = m.stem=='SM_Kit_D4_15'
    with m.at(y=5):
        _handrail(m, 2*half-12, 4 if tea else 5, 'leaf' if tea else 'kite')
    if tea:
        _shade(m, half-102, 2, 331, 136, 31)
        _shade(m, half-248, 2, 331, 138, 10)
    else:
        # Open bamboo frames. Eight bows seat in two octagonal collars,
        # leaving the sky visible between the ribs.
        for i, hang in enumerate((275, 248, 263)):
            u = half-91-109*i
            m.box(WOOD, u, -3, hang+28, 3.5, 4, 312-hang)
            m.box(DRY, u, -3, 325, 15, 11, 13)
            for j in range(8):
                a, b = math.pi*j/4, math.pi*(j+1)/4
                def rib(t, z):
                    r = 21 if z else 35
                    return u+r*math.cos(t), -3+r*math.sin(t), hang+z
                for s in (-1, 1):
                    m.beam(DRY, rib(a, 32*s), rib(b, 32*s), 4, 4)
                    m.beam(WOOD, rib(a, 0), rib(a, 32*s), 3, 3)
            m.box(WOOD, u, -3, hang+30, 44, 4, 4)



def _fret(m, points, size=4, y=2, mat=DRY, depth=5):
    """Sweep a rectangular section through true mitres, sharing the cut faces."""
    loop = points[0]==points[-1]
    tangents = []
    for (a, b), (c, d) in zip(points, points[1:]):
        length = math.hypot(c-a, d-b)
        tangents.append(((c-a)/length, (d-b)/length))
    verts, faces = [], []
    for i, (x, z) in enumerate(points[:-1] if loop else points):
        ax, az = tangents[i-1] if i or loop else tangents[0]
        bx, bz = tangents[min(i, len(tangents)-1)]
        if not loop and i in (0, len(tangents)):
            lap = .6 if i else -.6
            x, z = x+lap*ax, z+lap*az
        # Intersection of the two offset centre lines at the corner.
        scale = size*.5/(1+ax*bx+az*bz)
        u, v = -(az+bz)*scale, (ax+bx)*scale
        for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            verts.append((x+t*u, y+s*depth/2, z+t*v))
    for i in range(len(tangents)):
        cur, nxt = 4*i, (4*i+4)%len(verts)
        for k in range(4):
            j = (k+1)%4
            faces.append((cur+k, cur+j, nxt+j, nxt+k))
    if not loop:
        faces.extend([(3, 2, 1, 0), tuple(range(len(verts)-4, len(verts)))])
    m.solid(mat, verts, faces)


def _roundel(m, x, z, radius, size, sides):
    r = radius-size/2
    ring = [(x+r*math.cos(math.tau*i/sides), z+r*math.sin(math.tau*i/sides)) for i in range(sides)]
    _fret(m, ring+ring[:1], size, y=0, mat=WOOD, depth=8)


def _sash(m, span, height, radius):
    """Brace the round light against jambs, header and sill."""
    mid = height/2
    _roundel(m, 0, mid, radius, 6, 32)
    for hand in (-1, 1):
        for end in (-1, 1):
            x = hand*.535*radius
            z = mid+end*.535*radius
            u = hand*span/2
            v = mid+end*mid
            _fret(m, [(x, v), (x, z+end*.32*radius)], 5)
            _fret(m, [(u, z), (.82*hand*radius, z)], 5)
            _fret(m, [(u, v-25*end), (u-16*hand, v-25*end), (u-16*hand, v)], 4, -1, WOOD)
    # The opening is split into bays smaller than a body. Keep the collision
    # entirely inside its frame, flush with the two faces of the hoop.
    m.hull(0, 0, 0, span, 8, height)


def rear_light(m, span, height):
    """Work left in the last open ground-floor bay, seen from the entry."""
    if m.stem=='SM_Kit_D4_11':
        for x, z, r in ((-32, 129, 25), (36, 94, 27)):
            m.box(WOOD, x, 3, z+r, 2.8, 4, height-z-r+2)
            _fret(m, [(x-r, z), (x-10, z+r), (x+10, z+r), (x+r, z),
                      (x+10, z-r), (x-10, z-r), (x-r, z)], 3.8)
            for side in (-1, 1):
                m.box(WOOD, x, 1, z+side*r-3, 29, 10, 6)
                _fret(m, [(x+side*3, z+r), (x+side*11, z), (x+side*3, z-r)], 2.8, 1, WOOD)
            m.turned(DRY, x, 1, z-r-31, [(5, 0), (2, 20), (5, 24), (3, 29)], 8)
    elif m.stem=='SM_Kit_D4_12':
        x = -.27*span
        m.box(WOOD, x, 6, height-30, 4, 5, 32)
        m.box(WOOD, x, 6, height-34, 65, 9, 9)
        leaf = ('LatticeClamp', .451, .13, .488, .87)
        m.box(DRY, x, 7, 52, 51, 2, height-82, finishes={2: leaf, 4: leaf})
        m.box(DRY, x, 7, 49, 61, 7, 6)
        with m.at(x, -13, 0, math.pi):
            _bamboo(m, 0, 52, height-82, 1)
        u = span/2
        for z, hand in ((0, 1), (height, -1)):
            _fret(m, [(u-19, z), (u-19, z+hand*48), (u, z+hand*48)])
            _fret(m, [(u-41, z), (u-41, z+hand*24), (u, z+hand*24)], y=-1)
    elif m.stem=='SM_Kit_D4_13':
        m.box(WOOD, 0, 2, height-24, span+5, 5, 4)
        leaf = ('LatticeClamp', .451, .14, .488, .86)
        for x, drop in ((-38, 37), (0, 64), (38, 46)):
            m.box(DRY, x, 4, height-24-drop, 30, 2, drop+2, finishes={2: leaf, 4: leaf})
            for edge in (-10, 10):
                m.box(WOOD, x+edge, 3, height-31, 4, 8, 15)
                m.turned(STONE, x+edge, 8, height-22, [(1.5, 0), (2, 10)], 8, True)
    elif m.stem=='SM_Kit_D4_14':
        _sash(m, span, height, 52)
        mid = height/2
        for i in range(5):
            angle = math.pi/2+math.tau*i/5
            a, b = math.cos(angle), math.sin(angle)
            _fret(m, [(a*u-b*v, mid+b*u+a*v) for u, v in
                      ((6, 0), (25, 12), (39, 10), (48, 0), (39, -10), (25, -12), (6, 0))])
        m.turned(DRY, 0, 7, mid, [(6, 0), (10, 3), (10, 10), (6, 13)], 12, True)
    elif m.stem=='SM_Kit_D4_15':
        _shade(m, -span/4, 0, height-7, span/2-4, 13)
        _shade(m, span/4, 0, height-7, span/2-4, 5)
        m.box(WOOD, 0, 0, 32, span+4, 7, 6)
        for x in (-36, 0, 36):
            _fret(m, [(x-11, 0), (x-11, 14), (x+11, 14), (x+11, 34)])
    elif m.stem=='SM_Kit_D4_16':
        _sash(m, span, height, 64)
        # A pair of receding peaks. The upper contour folds back into
        # the moon, and the lower one into the stepped banks of the river.
        _fret(m, [(-58, 78), (56, 78)], 4.5, y=-1)
        _fret(m, [(-47, 54), (-31, 54), (-20, 64), (18, 64), (27, 59), (47, 59)], 3)
        _fret(m, [(-55, 78), (-42, 103), (-32, 108), (-24, 127), (-18, 125),
                  (-4, 95), (5, 90), (13, 78)], 4.5)
        _fret(m, [(-42, 78), (-29, 88), (-22, 103), (-15, 95), (-13, 86), (-4, 78)], 3, 1, WOOD)
        _fret(m, [(3, 89), (19, 111), (25, 108), (36, 93), (44, 93), (51, 78)], 4, -2)
        _roundel(m, 21, 124, 15, 4.5, 16)
        _fret(m, [(-3, 137), (17, 137), (27, 144), (42, 144)], 3, 3, WOOD)
        _fret(m, [(4, 54), (18, 54), (27, 47), (32, 47)], 3, -1)


def tea_outlet(m, half, depth):
    """Return the slate bed over the timber at each end of the rear gutter."""
    for hand in (-1, 1):
        # Local -Y runs from the gutter towards the open end. A pair of
        # splayed cheeks leaves a 33 cm throat between the two drips.
        with m.at(hand*half, depth-49, 0, hand*math.pi/2):
            m.box(TILE, 0, -3, 700, 44, 9, 5)
            m.box(STONE, 0, -5, 696, 41, 6, 5)
            for sign in (-1, 1):
                m.beam(TILE, (sign*39, 38, 708), (sign*20, 2, 706), 6, 10)
                m.box(TILE, sign*20, -1, 699, 7, 14, 12)
                m.box(WOOD, sign*15, 1, 684, 6, 8, 13)
                m.beam(WOOD, (sign*15, 4, 682), (sign*15, -5, 697), 5, 6)
                m.turned(TILE, sign*20, -6, 703, [(3.4, 0), (3.8, 1.4), (2, 2)], 10, True)
            for i in range(-2, 3):
                m.box(TILE, i*7, -4, 698, 4, 7, 3)

        # Tile return over the top of each exposed end tie. Keep the lip
        # within the eave, including the two small stops at the back.
        with m.at(hand*(half-49), depth, 0, math.pi):
            m.box(TILE, 0, 0, 699.2, 19, 16, 3.8)
            m.box(STONE, 0, -6, 697, 15, 4, 4.3)


def painter_ridge(m, half, peak, barrel):
    """Lap fired ridge tiles away from a moon seal towards both firebreaks."""
    for sign in (-1, 1):
        for i in range(10):
            a, b = 15+(half-31)*i/10, 15+(half-31)*(i+1)/10
            barrel(m, (sign*(a-1), 0, peak-21), (sign*b, 0, peak-21), 13)
        # Each end rises in three small steps beneath the turned terminal.
        end = sign*(half-23)
        m.box(TILE, end, 0, peak-22, 39, 32, 10)
        m.box(STONE, end, 0, peak-14, 32, 23, 5)
        m.box(TILE, end, 0, peak-10, 35, 28, 5)
        m.turned(TILE, end, 0, peak-6, [(13, 0), (12, 3), (6, 6)], 12)
        for face in (-1, 1):
            with m.at(end, 0, peak-20, 0 if face==-1 else math.pi):
                m.turned(TILE, 0, -13, 0, [(9, 0), (11, 3), (10, 6), (6, 7)], 12, True)
                m.turned(STONE, 0, -19, 0, [(5, 0), (4, 2), (2, 2.8)], 12, True)

    m.box(TILE, 0, 0, peak-24, 45, 39, 12)
    m.box(STONE, 0, 0, peak-13, 37, 32, 5)
    m.box(TILE, 0, 0, peak-9, 42, 34, 6)
    m.box(TILE, 0, 0, peak-5, 29, 25, 5)
    for angle in (0, math.pi):
        with m.at(angle=angle):
            m.turned(TILE, 0, -16, peak-16, [(10, 0), (13, 4), (11.5, 7), (9, 8)], 16, True)
            m.turned(STONE, 0, -23, peak-16, [(8.5, 0), (7.5, 2.2)], 16, True)
            _fret(m, [(-7, peak-20), (-2, peak-13), (4, peak-20)], 1.8, -25, TILE, 2)
            m.turned(TILE, 3, -25, peak-13, [(2.25, 0), (2, 1.2)], 10, True)
