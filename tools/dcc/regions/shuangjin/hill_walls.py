"""Flush masonry and framed party walls on the Shuangjin terraces and ridge.

Coordinates in a return are along the wall, inwards from the lot line and
up from the finished boards. Work in centimetres, including relief depth.
"""

from math import cos, sin

from build_shuangjin_kits import DRY, LIME, PI, STONE, WOOD


def course_bed(m, half, depth):
    """Back the sole stones without a second skin at their exposed face."""
    # The 19 cm sole is centred 10 cm inside the wall. Keep its outer
    # face visible and set the continuous backing 1.25 cm behind it.
    outside, inside = 1.75, 23.5
    center = (outside+inside)/2
    span = inside-outside
    party = m.row['typology'] == 'PartyShophouse'
    # The party wall has its own 20 cm sole. Keep the inner 3.5 cm
    # ledge under the skirting. Stop at the back course on both sides.
    edge = 18 if party else outside
    for hand in (-1, 1):
        m.box(STONE, hand*(half-(edge+inside)/2), (1-inside)/2, -42,
              inside-edge, 2*depth-1-inside, 54)
        if not party:
            for end in (-1, 1):
                _foot(m, hand*(half-12.6), end*(depth-12.6), hand+2*end)
    m.box(STONE, 0, depth-center, -42, 2*(half-outside), span, 54)


def porch_post(m, half, hand, recess):
    """Let the rebate post bear on the sole without two visible faces.

    The 20 cm sole and girt stand 2 cm proud of the room lining. Stop
    the timber shoulder 1 cm inside each. Retain the solid post hull.
    """
    y, length = (recess+7)/2, recess+22
    m.hull(hand*(half-11), y, -17, 18, length, 362)
    outside = 6.5
    for lower, upper, inner in ((-17, 43, 19), (43, 334, 20), (334, 345, 19)):
        m.box(WOOD, hand*(half-(inner+outside)/2), y, lower,
              inner-outside, length, upper-lower)


def seat_ends(half, depth):
    """House transverse timbers and boards 6.5 cm inside the party walls.

    Cut the member before UV projection. Keep the full structural bearing
    for collision, stopping only the two outside jambs at the lot line.
    """
    def fit(m, dims, hit):
        x, y, z, width, length, height = dims
        # Only transverse members. Leave the gallery deck, street stones,
        # foundation and the roof deck intact beyond the return.
        if abs(m.frame[4]) > 1e-6 or z+m.frame[2] < -42:
            return dims, hit
        u, v, _ = m.world((x, y, z))
        if abs(v)-length/2 >= depth-.001 or abs(u)+width/2 <= half-6.5:
            return dims, hit

        def cut(limit):
            left = max(u-width/2, -limit)
            right = min(u+width/2, limit)
            if left >= right:
                raise ValueError(f'{m.stem}: member outside the return')
            shift = ((left+right)/2-u)*m.frame[3]
            return x+shift, y, z, right-left, length, height

        if hit:
            m.hull(*(cut(half) if abs(u)+width/2 > half+.001 else dims))
        return cut(half-6.5), False

    return fit


# Centres of uninterrupted stones on T_Arch_StoneAshlar, in UV space
# from the top left. The narrow faces use a little less than a third of
# the sheet. Keep the mortar in the actual gaps, clear of the bevels.
_STONES = ((.424, .049), (.728, .182), (.208, .333), (.56, .319),
           (.169, .9), (.49, .898), (.754, .044), (.803, .916))


def _foot(m, x, y, stone):
    """A square seat where the two wall plates end under a corner post."""
    pts = [(x+a*r, y+b*r, z) for z, r in ((-8, 12.5), (19.5, 12.5), (22, 10))
           for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    faces = [(3, 2, 1, 0), (8, 9, 10, 11)]
    charts = {}
    # Align both courses of the shoulder with the grain on the block.
    u, v = _STONES[stone % len(_STONES)]
    scale = m.density/204800
    for ring in (0, 4):
        for j in range(4):
            a, b = ring+j, ring+(j+1)%4
            side = (a, b, b+4, a+4)
            axis = j % 2
            charts[len(faces)] = [
                (u+(pts[i][axis]-(x, y)[axis])*scale, 1-v+(pts[i][2]-7)*scale)
                for i in side]
            faces.append(side)
    m.solid(STONE, pts, faces, charts=charts)


def _dressed(m, mat, x, width, lower, upper, face, bevel, heel=6.15, stone=None):
    """Four small arrises catch light at the joints in a stone or timber."""
    points = []
    for y, cut in ((face, bevel), (face+bevel, 0), (heel, 0)):
        a = width/2-cut
        points.extend(((x-a, y, lower+cut), (x+a, y, lower+cut),
                       (x+a, y, upper-cut), (x-a, y, upper-cut)))
    faces = [(0, 1, 2, 3), (11, 10, 9, 8)]
    for i in (0, 4):
        for j in range(4):
            a, b = i+j, i+(j+1)%4
            faces.append((a, a+4, b+4, b))
    charts = {}
    if stone is not None:
        u, v = _STONES[stone % len(_STONES)]
        # Continue the same grain across all four raked edges.
        scale = min(.269/width, m.density/204800)
        for i in (0, 2, 3, 4, 5):
            charts[i] = [(u+(points[j][0]-x)*scale,
                          1-v+(points[j][2]-(lower+upper)/2)*scale)
                         for j in faces[i]]
    m.solid(mat, points, faces, charts=charts)


def _ashlar(m, half, style, ridge):
    # Break joints between the two courses. The unbroken stone behind
    # the gaps continues into the footing. Leave a narrow projecting cap.
    n = 8 + (style == 2) + ridge
    span = 2*half/n
    for course, (low, high) in enumerate(((-5, 16.5), (17.6, 39))):
        ends = [-half] + [span*(i+1-.5*course)-half for i in range(n-1+course)] + [half]
        for i, (a, b) in enumerate(zip(ends, ends[1:])):
            setback = .55 + .22*((i*3+course+style)%5)
            _dressed(m, STONE, (a+b)/2, b-a-1.1, low, high, setback, .85,
                     stone=i*3+style+course)
    for i in range(n):
        x = -half+(i+.5)*span
        _dressed(m, STONE, x, span-.55, 39.6, 48.5, .05, 1.05, stone=i*5+1)
    _dressed(m, WOOD, 0, 2*half-1.4, 48.5, 62, .6, .8)


def _knee(m, x, hand, top, reach):
    """A housed brace with plumb heel and level seat under the rail."""
    corners = ((0, 0), (0, -13), (reach+12, reach), (reach-1, reach))
    profile = [(x+hand*u, top-reach+v) for u, v in corners]
    if hand < 0:
        profile.reverse()
    pts = [(u, y, z) for y in (1.35, 6.3) for u, z in profile]
    m.solid(WOOD, pts, [(0, 1, 2, 3), (7, 6, 5, 4),
                        (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])


def _inlay(m, profile, lip, back):
    """Cut a closed fret piece from a counterclockwise XZ profile."""
    n = len(profile)
    points = [(x, y, z) for y in (lip, back) for x, z in profile]
    faces = [tuple(range(n)), tuple(reversed(range(n, 2*n)))]
    for i in range(n):
        j = (i+1)%n
        faces.append((i, n+i, n+j, j))
    m.solid(WOOD, points, faces)


def _octagon(m, center, z):
    """An octagonal blind light with four offset key frets under the gable."""
    # Mitre eight pieces around each ring. A smaller ring sits behind
    # the first, with a narrow exposed shoulder between the two.
    with m.at(x=center, z=z):
        for radius, inside, lip in ((70, 61, .55), (61, 56, 2.1)):
            for i in range(8):
                a, b = PI*(2*i+1)/8, PI*(2*i+3)/8
                outline = [(r*cos(t), r*sin(t)) for r, t in (
                    (radius, a), (radius, b), (inside, b), (inside, a))]
                _inlay(m, outline, lip, 6.25)
        for i in range(4):
            # Fit the two through-bars to the octagon, and stop the
            # stepped return halfway across the neighbouring bar.
            def carve(corners):
                u, v = cos(i*PI/2), sin(i*PI/2)
                _inlay(m, [(u*x-v*h, v*x+u*h) for x, h in corners], 3.2, 6.35)

            def batten(a, b, c, d):
                carve(((a, b), (c, b), (c, d), (a, d)))

            batten(-16, 12, 12, 16)
            batten(-16, 16, -12, 51.75)
            batten(-12, 34, 18, 38)
            batten(14, 26, 18, 34)
            batten(4, 22, 18, 26)
            diagonal = 56*(cos(PI/8)+sin(PI/8))
            carve(((28-diagonal, 28), (-16, 28), (-16, 32), (32-diagonal, 32)))
            # A small peg on each of the four straight shoulders.
            a = i*PI/2
            m.turned(WOOD, 60.5*cos(a), 1.25, 60.5*sin(a),
                     [(2.05, 0), (2.05, 1), (1.6, 1.25)], 8, True)


def _screen(m, center, top, width, ridge, paired):
    """A blind high panel. The wall behind it stays solid on the party line."""
    height = 96 if ridge else 74
    bottom = top-height
    x0, x1 = center-width/2, center+width/2
    for x in (x0+3.5, x1-3.5):
        _dressed(m, WOOD, x, 7, bottom, top, 1.2, .6)
    for z in (bottom, top-7):
        _dressed(m, WOOD, center, width-14, z, z+7, 1.05, .7)
    x0 += 7
    x1 -= 7
    y0, y1 = bottom+7, top-7
    if ridge:
        # Overlapping raked slats close the headland panels to salt spray.
        pitch = (y1-y0)/10
        for i in range(10):
            z = y0+pitch*i
            strip = [(4, z), (6.1, z), (6.1, z+pitch), (1.8, z+1.35)]
            pts = [(x, y, h) for x in (x0, x1) for y, h in strip]
            m.solid(WOOD, pts, [(3, 2, 1, 0), (4, 5, 6, 7),
                                (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
        for offset in (-.19, .19):
            m.box(WOOD, center+offset*width, 1.8, y0, 5, 2.6, y1-y0)
    else:
        # A square fret with double rails and a little more air in the centre.
        n = 6 if paired else 5
        step = (x1-x0)/n
        for i in range(1, n):
            x = x0+i*step
            m.box(WOOD, x, 4.05, y0, 3.6, 4.4, y1-y0)
            if i == n//2 and not paired:
                continue
            for z in (y0+12, y1-16):
                m.box(WOOD, x, 2.55, z, 7, 2.6, 4)
        for i in range(n):
            for z in (y0+12, y1-15):
                m.box(WOOD, x0+(i+.5)*step, 4.3, z, step-3.6, 4, 3)


def _frame(m, half, style, ridge, reverse):
    # Unequal central and end bays, set out from the sill. Three broad
    # panels on the low headland house, finer bays in the terrace lanes.
    divisions = {
        (True, 2): (0, .29, .71, 1),
        (True, 3): (0, .24, .48, .76, 1),
        (False, 2): (0, .21, .50, .79, 1),
        (False, 3): (0, .18, .39, .61, .82, 1),
    }[ridge, style]
    centers = [(2*t-1)*(half-12) for t in divisions]
    if reverse:
        centers = [-x for x in reversed(centers)]
    widths = [23]+[17 if ridge else 15]*(len(centers)-2)+[23]
    for z, end, inset in ((316, 335, 1.0), (335, 362, .15), (362, 371, 1.75),
                          (371, 387, .8), (676, 694, 1.25), (694, 710, .35)):
        _dressed(m, WOOD, 0, 2*half-1.2, z, end, inset, 1.05)

    for base, head in ((62, 316), (387, 676)):
        upper = base > 360
        for x, w in zip(centers, widths):
            _dressed(m, WOOD, x, w, base, head, 1.05, 1.2)
            # The thicker bearing plate carries both shoulders of the post.
            _dressed(m, WOOD, x, min(w+10, 2*(half-abs(x))-.4),
                     head-16, head-1, .4, .55, heel=2.15)
            for z in (head-9, base+12):
                m.turned(WOOD, x, 2.2, z, [(2.6, 0), (2.6, 1.8), (2.1, 2.2)], 10, True)
        for i, (a, b) in enumerate(zip(centers, centers[1:])):
            left, right = a+widths[i]/2, b-widths[i+1]/2
            span = right-left
            midpoint = (left+right)/2
            step = len(centers)-2-i if reverse else i
            shutter = (step == 1 if style == 2 and ridge else step%2 == (style+reverse)%2)
            if upper and shutter and style == 2 and ridge:
                _octagon(m, midpoint, head-111)
            elif upper and shutter:
                width = min(156, span-30)
                _screen(m, midpoint, head-15, width, ridge, style == 3)
            else:
                reach = min(span/4, 48 if ridge else 33)
                for x, hand in ((left, 1), (right, -1)):
                    _knee(m, x, hand, head, reach)
            if upper and not ridge:
                _dressed(m, WOOD, midpoint, span, base+42, base+50, 2, .7)


def returns(m, half, depth, style, district):
    """Each gable receives one frame over the two storeys."""
    for side in (1, 3):
        with m.at(angle=side*PI/2):
            with m.at(y=-half):
                # Single skin through the joist level. Keep the old 18 cm
                # room face and 20 cm sole, sill and head on the inside.
                for mat, low, high, inner in (
                    (STONE, -26, 43, 20), (LIME, 43, 334, 18),
                    (DRY, 334, 360, 20), (STONE, 360, 403, 20),
                    (LIME, 403, 694, 18), (WOOD, 694, 720, 20),
                    (LIME, 720, 725, 18),
                ):
                    # Above the floor girt the weather face is lime.
                    # Keep stone on the room side behind the baseboard.
                    finish = {2: LIME} if low == 360 else None
                    m.box(mat, 0, (inner+6)/2, low, 2*depth, inner-6, high-low,
                          finishes=finish)
                _ashlar(m, depth, style, district == 6)
                _frame(m, depth, style, district == 6, side == 3)
