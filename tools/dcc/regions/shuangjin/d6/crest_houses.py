"""The votive cutter, tea rest, scripture room and incense house at Shrine East Cross.

The same sill accepts a moving actor or a separate shutter/arcade frame.
The frontage looks down local -Y. Heights are from finished boards, in cm.
"""

from __future__ import annotations

import math

from shuangjin_common import CREST_RETURNS
from build_shuangjin_kits import (
    DRY, LIME, PI, ROUGH_HALF, ROUGH_HEAD, STONE, TILE, WOOD,
    barrel, boards, lattice, portal,
)


def _shaft(m, x, y, top, wide, base=0):
    """An arrised saltwood post tenoned into a two-step stone shoe."""
    a = wide/2
    for z, edge, h in ((0, a+5, 7), (7, a+3, 14)):
        m.turned(STONE, x, y, base+z,
                 [(edge-1, 0), (edge, 1.5), (edge, h-1.5), (edge-1, h)], 8)
    with m.at(x, y, base+20):
        section = ((-a+1, -a), (a-1, -a), (a, -a+1), (a, a-1),
                   (a-1, a), (1-a, a), (-a, a-1), (-a, 1-a))
        ends = [tuple(range(7, -1, -1)), tuple(range(8, 16))]
        faces = ends + [(i, (i+1) % 8, (i+1) % 8+8, i+8) for i in range(8)]
        m.solid(WOOD, [(u, v, h) for h in (0, top-base-20) for u, v in section], faces)
        m.box(WOOD, 0, 0, 2, wide+1.5, wide+1.5, 7)
    m.hull(x, y, base, wide+1, wide+1, top-base)


def _blind(m, x, y, top, span, drop, pull):
    """A reed screen around a cross spindle, suspended on two knotted ties."""
    # Hang the slats free of the paper behind. The last few rows lap
    # the roll to leave a round shadow where the loose end returns.
    with m.at(x, y, top):
        m.box(WOOD, 0, 1.5, -3, span+7, 7, 6)
        n = math.ceil(drop/2.7)
        for i in range(n):
            m.box(DRY, 0, -.25-i*.019, -drop*(i+1)/n, span-(i*7 % 5)*.2, 1.8, drop/n-.31)
        with m.at(-span/2-2.5, -6.8, -drop, PI/2):
            m.turned(WOOD, 0, 0, 0, [(3.4, 0), (3.4, span+5)], 12, True)
            m.turned(DRY, 0, 0, 0, [(9, 2.5), (9, span+2.5)], 14, True)
            for i in range(22):
                angle = i*2*PI/22
                m.turned(DRY, 9*math.cos(angle), 0, 9*math.sin(angle),
                         [(1.28, 2.4), (1.32, span+2.6)], 6, True)
            # Spiral end grain and the two bindings run round the roll.
            for a in (2.25, span+2.75):
                m.turned(WOOD, 0, 0, 0, [(6.6, a-.2), (6.6, a+.2)], 10, True)
            for s in (-1, 1):
                a = 2.5+span*(.5+s*.32)
                for k in (-1, 1):
                    m.turned(WOOD, 0, 0, 0, [(10.35, a+k*1.5-1), (10.35, a+k*1.5+1)], 12, True)
        for s in (-1, 1):
            u = s*span*.32
            m.beam(WOOD, (u, -1.5, -1), (u, -17, -drop+2), 1.42, 1.45)
            m.box(WOOD, u, 1.12, -drop+1, 1.55, 1.5, drop)
            # The free ends doubled through a short toggle.
            end = 14+(20 if s == pull else 0)
            m.beam(WOOD, (u, -17, -drop+2), (u+s*2, -19, -drop-end), 1.25, 1.25)
            m.turned(DRY, u+s*2, -19, -drop-end-7, [(1.4, 0), (2.1, 5), (1.8, 8)], 8)
        for i in (-2, -1, 0, 1, 2):
            m.box(WOOD, span*i*.19, -1.4, -drop+1, .9, 1, drop)


def _casement(m, x, bottom, w, h, style, *, plain=False):
    """Set the sash back inside the reveal. The apron stops at the timber rail."""
    with m.at(x=x):
        for s in (-1, 1):
            m.box(WOOD, s*(w/2+5), 0, bottom-8, 10, 21, h+18)
            m.box(DRY, s*(w/2+4), 11, bottom-2, 7, 3, h+5)
        m.box(WOOD, 0, 0, bottom-10, w+23, 24, 10)
        m.box(DRY, 0, 11.8, bottom-7, w+16, 3.5, 5)
        m.box(WOOD, 0, 0, bottom+h, w+24, 22, 12)
        if plain:
            # Flush storm panels on the shuttered side of the workshop.
            n = max(4, round(w/13))
            m.box(WOOD, 0, 0, bottom, w, 4, h, hit=True)
            for i in range(n):
                m.box(DRY, (i+.5-n/2)*w/n, -3.5, bottom, w/n-.45, 3.5, h)
            for dz in (11, h-19):
                m.box(WOOD, 0, -7, bottom+dz, w, 4, 8)
                for s in (-1, 1):
                    m.box('tenon', s*(w/2-8), -10, bottom+dz+1, 5, 1, 6)
        else:
            lattice(m, 0, bottom, w, h, style, y=1)


def _plaster(m, length, height, lights):
    """A battered masonry base and a continuous lime wall between real openings."""
    hs = length/2
    m.box(STONE, 0, 0, -15, length, 20, 56, hit=True)
    m.box(DRY, 0, 9, -12, length, 9, 44)
    m.box(WOOD, 0, 0, 38, length, 21, 8)
    m.box(WOOD, 0, 0, height-17, length, 23, 17)
    m.box(DRY, 0, 8, height-22, length, 9, 12)
    n = max(2, round(length/83))
    for j in range(n):
        m.box(STONE, (j+.5-n/2)*length/n, -10.6, 6, length/n-.7, 3, 29)

    def fill(a, b, floor, top):
        if b-a > .01:
            m.box(LIME, (a+b)/2, 0, floor, b-a, 15, top-floor, hit=True)

    start = -hs
    for x, w, sill, h, style in lights:
        left, right = x-w/2, x+w/2
        if left < start or right > hs:
            raise ValueError(f"{m.stem}: overlapping window openings")
        fill(start, left, 42, height-12)
        fill(left, right, 42, sill)
        fill(left, right, sill+h, height-12)
        _casement(m, x, sill, w, h, style, plain=style == -1)
        start = right
    fill(start, hs, 42, height-12)


def _oculus(m):
    """Round light at the back of the incense shop. Close the square spandrels."""
    r, R, n = 63, 73, 32
    # Vertices at each corner of the square keep the plating watertight.
    xy = [(math.cos(2*PI*j/n), math.sin(2*PI*j/n)) for j in range(n)]
    for a, b in zip(xy, xy[1:]+xy[:1]):
        p, q = (
            tuple(89*u/max(map(abs, a)) for u in a), tuple(89*u/max(map(abs, b)) for u in b))
        m.solid(LIME, [(x, y, z) for y in (7.5, -7.5) for x,z in
                       ((a[0]*R, a[1]*R), p, q, (b[0]*R, b[1]*R))])
        for u, v, d in ((r, R, 11.5), (r+2, R-3, 13.5)):
            m.solid(WOOD, [(x*s, y, z*s) for y in (d, -d)
                           for (x,z),s in ((a,u),(a,v),(b,v),(b,u))])
    sheet = [(x*r,y,z*r) for y in (1.75,.25) for x,z in xy]
    paper = ('LatticeClamp', .0625, .04, .9375, .96)
    faces = [tuple(range(n-1,-1,-1)), tuple(range(n,2*n))]
    faces += [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    # Align the atlas ribs under the physical uprights on both faces.
    # Projecting from the first rim chord would rotate the paper bars.
    uv = [(.5+x*r/192, .5+z*.327) for x,z in xy]
    m.solid(WOOD, sheet, faces, finishes={0: paper, 1: paper},
            charts={0: uv[::-1], 1: uv})
    for x in range(-48, 49, 12):
        length = 2*math.sqrt(r*r-x*x)
        m.box(WOOD, x, -2, -length/2, 3, 5, length)
        m.box(DRY, x, 3, -length/2, 3, 4, length)
    for z in (-31, -25, 25, 31):
        w = 2*math.sqrt(r*r-z*z)
        m.box(WOOD, 0, -.25, z-2, w, 11, 4)
    m.hull(0, 0, -89, 178, 17, 178)


def _walking_mat(m):
    """The incense house keeps its split-cane mat tied across the boards.

    The thin reeds are bedded on the finished floor. The flat player
    bearing remains the continuous board hull at zero. No battens or
    box collisions across the aisle. A repaired edge has doubled twine.
    """
    with m.at(y=18):
        # A dark backing and two broad bound hems. Short strips run
        # crosswise, with small shifts in grain between adjacent reeds.
        m.box(WOOD, 0, 0, 0, 203, 376, .23)
        for j in range(164):
            pitch = 364/164
            y = (j-81.5)*pitch
            u = .513 + .022*math.sin(j*18.2)
            v = .083 + .029*(j % 17)
            grain = (DRY, u, v, u+.0059, v+.547)
            # Use the transverse, long-grain direction for each strip.
            with m.at(y=y, angle=PI/2):
                m.box(DRY, 0, 0, .21, pitch-.083, 197, .31+.027*math.cos(23*j),
                      finishes={1: grain})
        for s in (-1, 1):
            m.box(DRY, 0, s*185, .18, 204, 6.4, .62)
            m.box(WOOD, 0, s*185, .77, 198, 2, .11)
            for x in (24, 75, 93):
                m.box(WOOD, s*x, 0, .49, 1.6, 365, .16)
                for j in range(36):
                    m.box(DRY, s*x, (j-17.5)*10, .62, 2.1, 3.2, .1)
            m.box(DRY, s*100, 0, .19, 5, 364, .59)
            m.box(WOOD, s*99, 0, .76, 1.7, 364, .09)
            for i in range(12):
                y = i*3.2+58
                m.beam(LIME, (s*86, y, .56), (s*90, y+2, .57), .73, .17)
                m.beam(LIME, (s*90, y+2, .57), (s*86, y+3.2, .56), .73, .17)
        # Mark the three kneeling positions with a woven lozenge and
        # smaller nested key worked into the field.
        for row in (-126, 0, 126):
            for width, h in ((17, .57), (12, .62), (5, .66)):
                points = [(0, row-width*1.46), (width, row),
                          (0, row+width*1.46), (-width, row)]
                for a, b in zip(points, points[1:]+points[:1]):
                    m.beam(WOOD if width == 12 else LIME, (*a, h), (*b, h), 1.6, .15)


def _painting(m, x, bottom, w, h, hand):
    """Roller-ended lime ground with a continuous tree in low relief."""
    with m.at(x, 10, bottom):
        m.box(DRY, 0, -.85, 0, w, 2.7, h)
        m.box(LIME, 0, .66, h*.07, w-5.4, 1.1, h*.86)
        for z in (0, h):
            with m.at(-w/2-4, .3, z, PI/2):
                m.turned(DRY, 0, 0, 0, [(1.5, 0), (1.5, 5), (2.6, 5),
                         (2.6, w+3), (1.5, w+3), (1.5, w+8)], 10, True)
        for s in (-1, 1):
            m.beam(WOOD, (s*(w*.5+2), .2, h), (0, -.9, h+11), .82, .72)
        m.turned(DRY, 0, 1, h+11, [(1.61, 0), (1.34, 4)], 9, True)

        def stroke(points, weights, layer=0):
            # Each curved stroke narrows at the wet tip. Sink the lower
            # face in the ground so the grain catches light from one side.
            path = [(hand*a*w, b*h) for a,b in points]
            for j, ((ax,az),(bx,bz)) in enumerate(zip(path, path[1:])):
                length = math.hypot(bx-ax, bz-az)
                u,v = (az-bz)/length, (bx-ax)/length
                a,b = weights[j], weights[j+1]
                outline = ((ax+u*a,az+v*a), (bx+u*b,bz+v*b),
                           (bx-u*b,bz-v*b), (ax-u*a,az-v*a))
                m.solid(WOOD, [(x,y,z) for y in (1.12, 1.63+.096*layer)
                               for x,z in outline])

        def leaf(a, b, u, v, radius):
            # Bow the blade across a joint. Two long, asymmetric sections
            # and the small overlap of the tip read as a split brush mark.
            stroke([(a,b), (a+u*.36,b+v*.24+.016), (a+u*.71,b+v*.58+.011),
                    (a+u,b+v)], [.23,radius,radius*.77,.088], 4)

        def spray(a, b, size, sign):
            for j, (u,v) in enumerate(((.132,.066), (.2,.017), (.18,-.051),
                                       (.077,-.104), (-.01,-.085), (-.09,-.058))):
                leaf(a,b,sign*u*size,v*size,(.91+.28*(j%3))*size)

        if w > 65:
            # The rest-house scroll. Segmented bamboo with slim
            # offshoots. The younger cane bends away from the old one.
            strokes = [
                [(-.22,.138), (-.15,.278), (-.085,.419), (-.043,.546),
                 (.013,.676), (.072,.793), (.113,.878)],
                [(.084,.128), (.073,.28), (.067,.414), (.05,.527), (.034,.603)]]
            for i, cane in enumerate(strokes):
                stroke(cane, [(.95-i*.26)*(1.8-j*.22) for j in range(len(cane))])
                for j, (a,b) in enumerate(cane[1:-1]):
                    stroke([(a-.035,b+.006), (a,b), (a+.033,b-.002)], [.18,1.01,.29], 1)
            for a,b,u,v,q in ((-.15,.278,-.208,.375,.87),
                    (.067,.414,.23,.445,.9), (-.043,.546,-.21,.648,1.09),
                    (.013,.676,.193,.743,1.03), (.072,.793,-.054,.826,.89)):
                s = 1 if u>a else -1
                stroke([(a,b), (a+.61*(u-a),b+.024), (u,v)], [1,.76,.33], 2)
                spray(u, v, q, s)
            for x in (-.21, -.09, .11):
                leaf(x,.143,.088,.09,.72)
                leaf(x,.143,-.14,.049,.8)
        elif hand < 0:
            # The copyist's first leaf. A crooked harbour pine on the
            # brink repeats the silhouette above the open shore.
            stroke([(-.37,.2), (-.26,.244), (-.04,.209), (.136,.263),
                    (.32,.245)], [.31,1.19,.64,1.32,.11])
            stroke([(-.17,.216), (-.212,.32), (-.066,.444), (-.118,.505),
                    (-.035,.556), (.077,.688), (.11,.82)], [2,2.61,1.95,1.52,1.2,.91,.21])
            for a,b,u,v,spread in ((-.09,.458,.18,.481,.21), (-.024,.56,-.228,.588,.18),
                    (.054,.66,.212,.682,.178), (.098,.765,-.02,.777,.24), (.107,.799,.108,.828,.132)):
                stroke([(a,b), (u*.76+a*.24,v-.017), (u,v)], [1.16,.76,.27], 1)
                for j in range(13):
                    t = j/6-1
                    leaf(u,v,t*spread,.013+.033*(1-t*t)+.007*math.sin(j*5),.95)
        else:
            # A descending headland, twin islands, and return sails.
            for a,b,q in ((-.22,.69,.21), (.061,.571,.264),
                                        (-.232,.427,.206), (.226,.255,.158)):
                ridge = [(a+u*q,b+v) for u,v in
                         ((-.84,-.084),(-.52,-.041),(-.24,.017),(.06,.032),
                          (.17,.011),(.37,-.021),(.67,-.033),(.96,-.093))]
                stroke(ridge, [.08,.56,1.24,1.07,.61,1.1,.44,.09], 2)
                for j in range(7):
                    x = a+q*(j*.165-.56)
                    z = b-.026-abs(j-3)*.015
                    stroke([(x,z), (x-q*.054,z-.039), (x-q*.165,z-.061)],
                           [.16,.63,.087], 3)
            for a,b in ((-.169,.25), (-.022,.211)):
                stroke([(a-.07,b), (a,b-.01), (a+.09,b)], [.2,1.13,.11])
                stroke([(a,b), (a,b+.075)], [.61,.21])
                stroke([(a,b+.066), (a+.049,b+.022), (a+.009,b+.023)], [.13,1.76,.64])
            m.turned(WOOD, .217*w, 1.68, .779*h, [(6.6,0), (6.81,.68)], 14, True)
            m.turned(DRY, .217*w, 1.79, .779*h, [(5.5,0), (5.7,.52)], 14, True)
        m.box(WOOD, hand*w*.27, 1.44, h*.13, 4.8, .87, 5.6)
        m.box(LIME, hand*w*.27, 1.94, h*.13+1.2, 2.6, .28, 3.2)


def _backboard(m, kind):
    """Cut paper, a tea scroll and the copyist's paired rollers."""
    if kind == 12:
        _painting(m, 0, 67, 82, 171, 1)
    elif kind == 13:
        for side in (-1, 1):
            _painting(m, side*39, 59, 58, 128, side)
        for x in (-109, 109):
            m.box(DRY, x, 9, 56, 11, 6, 149)
            for z in (75, 183):
                m.box(WOOD, x, 12, z, 8, 3, 11)
    else:
        # A horizontal holder clips each proof by its top edge. The
        # endmost proof is still uncut. Stencils hang below the sill.
        m.box(DRY, 0, 10, 79, 212, 6, 9)
        for j in range(7):
            x = -87+29*j
            h = 29 if j % 2 else 32
            m.box(LIME, x, 11.5, 82-h, 23, 1.5, h)
            m.box(WOOD, x, 13, 77, 6, 4, 9)
            if j == 6:
                continue
            for a in range(10):
                t = a*PI/5+.12*j
                u,v = math.sin(t), math.cos(t)
                # Match the ten leaves cut into the stamp at the bench.
                m.solid(WOOD, [(x+u*r-v*s, y, 65+v*r+u*s) for y in (12.13,12.83)
                               for r,s in ((1.5,0), (5,1.26), (8.2,0), (5,-1.26))])
            m.turned(DRY, x, 14, 65, [(2.4, 0), (2.7, 2)], 8, True)


def _walls(m, half, depth, kind):
    # The high forecourt wall holds the archives out of the road's direct
    # light. The two tea sashes sit at the height of a guest on a stool.
    for side in (-1, 1):
        if kind == 11:
            lights = [(-106, 109, 125, 118, 2), (82, 130, 125, 118, -1 if side < 0 else 2)]
        elif kind == 12:
            lights = [(-110, 120, 97, 147, 1), (79, 164, 97, 147, 2)]
        elif kind == 13:
            lights = [(-94, 79, 187, 83, 0), (64, 79, 187, 83, 0)]
        else:
            lights = [(22*side, 168, 151, 112, 1)]
        with m.at(x=side*(half-12), angle=side*PI/2):
            _plaster(m, depth*2-32, 360, lights)
            for j in (-1, 1):
                m.box(WOOD, j*(depth-20), 0, -7, 21, 26, 371, hit=True)
                m.box(DRY, j*(depth-20), 11, 6, 22, 8, 341)
            for q in (-1, 1):
                m.beam(WOOD, (q*(depth-43), -8, 281), (q*(depth-130), -8, 346), 12, 11)
    with m.at(y=depth-12, angle=PI):
        if kind == 14:
            # The round light is a focal surface from the doorway.
            for side in (-1, 1):
                w = half-12-89
                with m.at(x=side*(89+w/2)):
                    _plaster(m, w, 360, [(0, 110, 153, 97, 2)])
                m.box(WOOD, side*96, 0, 0, 14, 22, 359, hit=True)
            m.box(STONE, 0, 0, -17, 178, 21, 60, hit=True)
            m.box(LIME, 0, 0, 41, 178, 15, 57, hit=True)
            m.box(LIME, 0, 0, 276, 178, 15, 79, hit=True)
            for z in (39, 343):
                m.box(WOOD, 0, 0, z, 179, 21, 17)
            with m.at(z=187):
                _oculus(m)
            m.box(DRY, 0, 10, 3, 180, 10, 27)
        else:
            lights = {
                11: [(-123, 119, 114, 136, 1), (62, 164, 114, 136, 0)],
                12: [(-134, 118, 98, 149, 2), (134, 118, 98, 149, 2)],
                13: [(0, 140, 215, 69, 1)],
            }[kind]
            _plaster(m, half*2-24, 360, lights)
            _backboard(m, kind)
            for side in (-1, 1):
                m.box(WOOD, side*(half-118), -7, 39, 12, 9, 304)
                m.box(DRY, side*(half-118), 8, 40, 12, 7, 306)
            if kind == 12:
                _blind(m, -134, -17, 282, 129, 75, -1)


def _porch(m, half, depth, kind):
    # The shop frames include jambs, a header and a fitted sign band.
    # Do not run a second portal through the folded shutters.
    shop = kind in (11, 14)
    left = {11: 210, 12: 176, 13: 176, 14: 200}[kind]
    with m.at(y=-depth):
        if shop:
            m.box(DRY, 0, 0, -31, left*2+3, 36, 26)
            m.box(WOOD, 0, -9, -5, left*2, 18, 5)
            m.box(DRY, 0, 9, -5, left*2, 18, 5)
        else:
            portal(m, ROUGH_HALF, ROUGH_HEAD, 344)
            for side in (-1, 1):
                m.box(DRY, side*168, 9, -5, 16, 18, 5)
        m.hull(0, 0, -31, left*2, 36, 31)

        # Sills, full-depth backing, raised rails and a shuttered side bay.
        # The ward's paper is high on the archive and low beside tea seats.
        for s in (-1, 1):
            width = half-left-11
            mid = s*(left+width/2)
            setback = CREST_RETURNS[m.stem]
            with m.at(mid, setback):
                sill = {11: 112, 12: 91, 13: 163, 14: 106}[kind]
                lights = [(0, width-33, sill, 256-sill, -1 if kind == 11 and s < 0 else kind % 3)]
                _plaster(m, width, 348, lights)
                if (kind, s) in ((11, 1), (12, -1), (14, 1)):
                    _blind(m, 0, -16, 298, width-14, {11: 62, 12: 79, 14: 47}[kind], s)
                if (kind, s) == (14, -1):
                    # Broad counter rail for passing a wrapped purchase
                    # outside the queue. Its two brackets end in the stile.
                    m.box(WOOD, 0, -26, sill-8, width-18, 50, 8, hit=True)
                    for x in (-width*.34, width*.34):
                        m.beam(WOOD, (x,-8,sill-42), (x,-44,sill-7), 7, 8)
            m.box(WOOD, mid, 8, -22, width, 20, 22)
            m.hull(mid, 8, -22, width, 20, 22)
            # Narrow vertical weather stops clear both ends of each
            # moving leaf and remain behind the shutter stack on 034.
            m.box(WOOD, s*(left+5), setback/2+5, 0, 10, setback, 343, hit=True)
            m.box(WOOD, s*(half-10), setback/2+5, 0, 18, setback+25, 343, hit=True)
            m.box(WOOD, mid, setback/2, 323, width, setback+12, 24)
            _shaft(m, s*(half-21), -29, 341, 23, base=-.4)
            # Bridle joint pegged through the projecting end of the plate.
            m.beam(WOOD, (s*(half-21), -28, 277), (s*(half-21), 21, 330), 12, 15)
            m.box('tenon', s*(half-21), -41, 279, 9, 2, 6)
            m.box(WOOD, s*(half-21), -14, 323, 28, 67, 16)
            m.box(WOOD, s*(half-21), -15, 336, 35, 73, 9)
            m.box('scarf', s*(half-21), -49, 326, 17, 3, 10)
        # The two upper rails bear on the cheeks and the jambs below.
        m.box(WOOD, 0, -23, 340, 2*half, 31, 22, hit=True)
        m.box(WOOD, 0, -39, 341, 2*half-11, 4, 5)
        m.box(WOOD, 0, 14, 344, 2*half-18, 48, 16)
        m.box(DRY, 0, 28, 336, 2*left, 9, 16)
        for x in (-half+20, -left, left, half-20):
            m.box('tenon', x, -39, 345, 13, 2, 11)

        # Every hanging item bears on the underside of a genuine cleat.
        if kind == 12:
            # The wide summer screen shades the threshold. Its loose
            # toggles fall beside the leaf, outside the clear opening.
            for s in (-1, 1):
                m.box(WOOD, s*144, -21, 318, 15, 53, 12)
                m.beam(WOOD, (s*144, -8, 289), (s*144, -42, 322), 9, 10)
                m.box('tenon', s*144, -48, 320, 8, 1.5, 7)
            _blind(m, 0, -33, 320, 299, 21, -1)
        lamp_x = (half-17+(210 if shop else 165))/2
        m.box(WOOD, lamp_x, -26, 326, 44, 17, 14)
        m.box('tenon', lamp_x, -35, 328, 8, 1.4, 8)
        if 'TradeSign' in m.row['sockets']:
            x, y, z = m.row['sockets']['TradeSign']
            y += depth
            m.box(WOOD, x, (y+6)/2, z, 19, 14-y, 16)
            m.box('end', x, y-4.6, z+4, 12, 1, 8)


def _ceiling(m, half, depth, kind):
    # The two narrow open-front lamps sit under the second east joist
    # at +337. All tie beams bear on the side or end plates.
    m.box(DRY, 0, 0, 350, half*2-9, depth*2-9, 24, hit=True)
    rows = round(depth*2/29)
    for i in range(rows):
        m.box(DRY, 0, (i+.5-rows/2)*2*depth/rows, 348, half*2-19, 2*depth/rows-.37, 2)
    for i in range(-2,3):
        x = i*half/2.65
        m.box(DRY, x, 0, 337, 15, depth*2, 12)
        if kind == 13:
            m.box(DRY, x, 0, 336, 11, depth*2, 2)
    for s in (-1, 1):
        m.box(DRY, 0, s*(depth-30), 328, 2*half-18, 16, 10)
        u = s*(half-21)
        m.box(DRY, u, 0, 330, 17, depth*2-16, 22)
        for j in (-1, 1):
            m.beam(DRY, (u, j*(depth-22), 279), (u, j*(depth-96), 332), 10, 12)
            m.box(DRY, u, j*(depth-27), 318, 23, 29, 14)


def _cheek(m, x, edge, reach, steps):
    """One contiguous lime cheek up to the back of the last tile roll."""
    points = []
    faces = [(3, 2, 1, 0)]
    for i in range(math.ceil(steps*reach)+1):
        _, y, z = edge(min(i/steps, reach), 1)
        points.extend([(x-8, y, 357), (x+8, y, 357), (x+8, y, z-7), (x-8, y, z-7)])
        if i:
            start = (i-1)*4
            for j in range(4):
                a, b = start+j, start+(j+1)%4
                faces.append((a, b, b+4, a+4))
    faces.append(tuple(range(len(points)-4, len(points))))
    m.solid(LIME, points, faces)


def _wind_wall(m, x, span):
    """The archive's stepped masonry parapet rises clear of the roof.

    The top step continues on the other slope. An inset strip below
    each projecting cap catches shadow all along the three shoulders.
    """
    for a, b, h in ((0, 92, 517), (92, 183, 465), (183, span-22, 419)):
        center = -(a+b)/2
        m.box(LIME, x, center, 357, 19, b-a, h-357)
        m.box(TILE, x, center-1, h-7, 21, b-a+2, 4.5)
        m.box(LIME, x, center-3, h-4, 26, b-a+6, 6)
        m.box(TILE, x, center-5, h+1, 30, b-a+10, 7)
        m.box(TILE, x, -b-6, h-1, 31, 13, 13)
        m.hull(x, center, 357, 20, b-a, h-350)
        count = round((b-a)/17)
        for j in range(count):
            y = -a-(j+.5)*(b-a)/count
            with m.at(x-14, y, h+7, PI/2):
                m.turned(TILE, 0, 0, 0, [(3, 0), (3.65, 28)], 8, True)


def _roof(m, half, depth, peak, kind):
    """Two swept tile fields, through purlins and windward gable copings."""
    # The long south slope shelters the stalls. The high archive wall
    # screens the short return from the prevailing wind.
    offset, eave, curl, gauge = {
        11: (-22, 372, 12, 24),
        12: (0, 380, 21, 22),
        13: (-7, 375, 9, 21),
        14: (41, 370, 17, 23),
    }[kind]
    field = half-13
    count = 2*round(field/gauge)
    tip = peak-37
    for side in (-1, 1):
        span = depth+46+offset*side
        steps = round(span/31)
        with m.at(y=offset, angle=0 if side == 1 else PI):
            def edge(t, u):
                z = eave+(tip-eave)*(1-t)**1.42+curl*t*abs(u)**5
                return field*u, -t*span, z

            for end in (-1, 1):
                if kind == 13:
                    _wind_wall(m, end*(half-8), span)
                else:
                    _cheek(m, end*field, edge, (span-46)/span, steps)

            for i in range(steps):
                a, b = i/steps, (i+1)/steps
                # Adjacent strips share edges. The rolled laps sit on
                # the tile bed, with timber spars directly below.
                for j in range(10):
                    u, v = j/5-1, (j+1)/5-1
                    upper = [edge(t, f) for t,f in ((b,u),(b,v),(a,v),(a,u))]
                    uv = [(x*384/204800, y*423/204800) for x,y,z in upper]
                    m.solid(TILE, [(x,y,z-8) for x,y,z in upper]+upper,
                            charts={0:uv[::-1], 1:uv})
                for j in range(count+1):
                    u = 2*j/count-1
                    p, q = edge(a,u), edge(b,u)
                    barrel(m, p, q, 6.1)
                    if not j%2:
                        m.beam(WOOD, (*p[:2],p[2]-12), (*q[:2],q[2]-12), 9, 11)
                    if i == steps-1:
                        m.turned(TILE, *q, [(6.5,-2), (7.4,1), (7.4,4.6), (5,6.3), (2,7.8)], 10, True)
                        if not j%2:
                            m.box('end', q[0], q[1]-.8, q[2]-17, 9.2, 2, 9.3)
                if i in (2, steps//2, steps-2):
                    x,y,z = edge(a,0)
                    m.box(WOOD, x, y, z-30, 2*half+2, 16, 19)
                p, q = edge(a,0), edge(b,0)
                m.beam(None, (*p[:2],p[2]-5), (*q[:2],q[2]-5), 2*field, 13)
                for end in (-1,1):
                    p, q = edge(a,end), edge(b,end)
                    if kind == 13:
                        continue
                    x = end*(half-9)
                    m.beam(WOOD, (x,p[1],p[2]-11), (x,q[1],q[2]-11), 20, 20)
                    m.beam(TILE, (x,p[1],p[2]+1), (x,q[1],q[2]+1), 22, 10)
                    if kind == 12 or (kind == 14 and end*side < 0):
                        m.beam(LIME, (x,p[1],p[2]+13), (x,q[1],q[2]+13), 18, 19)
                        m.beam(TILE, (x,p[1],p[2]+24), (x,q[1],q[2]+24), 25, 8)
                    if i == steps-1:
                        m.box(TILE, x, q[1], q[2]-9, 23, 11, 23 if kind == 11 else 38)
            for j in range(count):
                p, q = edge(1,2*j/count-1), edge(1,2*(j+1)/count-1)
                m.beam(WOOD, (p[0],p[1]+6,p[2]-18), (q[0],q[1]+6,q[2]-18), 10, 14)

    with m.at(y=offset):
        m.box(TILE, 0, 0, tip-8, half*2, 33, 29, hit=True)
        # Flat saddle courses finish with a small upright at each verge.
        n = round(half/19)
        for j in range(n):
            x = ((2*j+1)/n-1)*half
            m.box(TILE, x, 0, tip+19, 2*half/n-.34, 37, 9)
        for side in (-1, 1):
            if kind == 13:
                continue
            x = (half-12)*side
            m.box(TILE, x, 0, peak-14, 35, 42, 14)
            m.box(WOOD, side*(half-9), 0, 352, 16, 17, tip-358)
            if kind == 11:
                # Short double braces beneath the cutter's king post.
                for hand in (-1, 1):
                    m.beam(WOOD, (side*(half-6), hand*104, 360),
                           (side*(half-6), hand*4, tip-33), 11, 10)
    for side in (-1, 1):
        m.box(WOOD, side*(half-11), 0, 348, 26, 2*depth+28, 21)
        m.box(WOOD, 0, side*(depth-6), 357, 2*half-18, 16, 23)


def house(m, half, depth, peak):
    kind = int(m.stem[-2:])
    m.box(STONE, 0, 0, -105, 2*half, 2*depth, 100, hit=True)
    m.box(DRY, 0, 0, -27, 2*half-9, 2*depth-9, 24)
    boards(m, -half, half, -depth+18, depth, 0, 5)
    if kind == 14:
        _walking_mat(m)
    _porch(m, half, depth, kind)
    _walls(m, half, depth, kind)
    _ceiling(m, half, depth, kind)
    _roof(m, half, depth, peak, kind)
