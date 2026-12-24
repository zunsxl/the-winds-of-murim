"""D5 south walks. Keep the passage through the landings level in both axes."""

from bisect import bisect_right
import math


ORCHARD = 'LNK_D5_SouthOrchardCross'
CREST = 'LNK_D5_SouthTerraceCrest'
RIDGE = 'LNK_D5_UpperRidgeHutong'

# First and last working bays, with a survey point on the original path.
# Preserve the sampling of the whole ribbon and the UV direction up the slope.
CUTS = {
    ORCHARD: (0, 124, 128, (22036.9, 8450.0)),
    CREST: (0, 176, 176, (22650.0, 14200.0)),
    RIDGE: (321, 387, 388, (22003.9, 14095.3)),
}


def ends(name, xy, normal):
    """Tuck the last stair under the cross street one joint past the kerb."""
    if name not in CUTS:
        return len(xy)-1
    _, end, old, point = CUTS[name]
    if len(xy) != old+1 or math.dist(xy[end], point) > 1:
        raise ValueError(f'Survey the southern junction on {name}')
    if name == CREST:
        # The end of the lower hutong is skew to this approach. Carry
        # the first flag back over the exposed corner of the joint.
        xy[0] -= xy[1]-xy[0]
        # Ease both approaches onto the axis of the covered colonnade.
        # The paving used to climb through the east gable and both seats.
        for j in range(98, 146):
            u = min(1., (j-97)/14, (146-j)/17)
            xy[j, 1] += (14350-xy[j, 1])*u*u*(3-2*u)
        for j in range(97, 147):
            dx, dy = xy[j+1]-xy[j-1]
            length = math.hypot(dx, dy)
            normal[j] = (dy/length, -dx/length)
    return end


def tread(name, index, top):
    """Replace the affected courses only. Distances and elevations in cm."""
    if name == ORCHARD:
        if index < 34:
            # A flush turn from Lower Hutong and a low loading edge at
            # the two sorting tables. Rise again beside the offering pot.
            if index < 6:
                return 1695
            return 1704 + 12*bisect_right((21, 25, 27, 28, 32), index)
        if 60 <= index < 100:
            # Follow the rising wall beyond the drying stall. The flight
            # used to climb through Mid Terrace Hutong, a 33.7 cm lip.
            # Keep a full landing opposite the moon gate (90 through 96).
            rises = (73, 75, 76, 78, 79, 81, 82, 84, 85, 87, 88, 90, 97, 98, 99)
            return 2052 + 12*bisect_right(rises, index)
    elif name == CREST:
        if index < 7:
            return 1764
        if 39 <= index <= 55:
            # Set the tee of the flight beyond the length of the bench.
            return 1824 + round(12.8*max(index-41, 0))
        if 73 <= index < 84:
            # Give the lower alley a level turn toward the shrine.
            return 2124 + 12*bisect_right((80, 82, 83), index)
        if 92 <= index < 130:
            # Fourteen 12 cm rises west of the west eave, then a single
            # datum from shoe to shoe. Preserve the old climb to the east.
            return min(2364, 2196+12*(index-91))
    elif name == RIDGE:
        if 331 <= index <= 332:
            return 2472  # cross the orchard stair on a single course
        if 358 <= index <= 360:
            return 2520  # keep the inner lane above the bank at house 091
        if index >= 382:
            return 2553  # run under the tea landing without coincident tops
    return top


# Heights of the original objects are kept in the authoritative connective
# records. The dressed courses fit their actual sills in the exported mesh.
STONE = 'CanalMasonryWrap'
FLAG = 'StoneWrap'


def shift_plate(m, first, u, v):
    """Move the new wrapped faces to another part of the stone or timber."""
    m.uvs[first:] = [(a+u, b+v) for a, b in m.uvs[first:]]


def raked_wood(m, a, b, width, height, *, solid=False):
    """Cut the long grain on the flat, then raise the rail and its box together."""
    first = len(m.verts)
    length = math.dist(a, b)
    c, s = (b[0]-a[0])/length, (b[2]-a[2])/length
    m.box('WharfTimberWrap', (length/2, 0, 0), (length, width, height), .94)

    def pitched(x, y, z):
        return (a[0]+x*c-z*s, y, a[2]+x*s+z*c)

    for v in m.verts[first:]:
        v.xyz = pitched(*v)
    if solid:
        m.block((length/2, 0, 0), (length, width, height))
        m.hulls[-1] = [pitched(*v) for v in m.hulls[-1]]


def west_rails(m, xy, normal):
    """Four open bays on either cheek. Shorten the inside run into the plinth."""
    west_rail(m, xy, normal, 1, (91, 95, 99, 103, 106))
    west_rail(m, xy, normal, -1, (91, 95, 98, 101, 104))


def west_rail(m, xy, normal, side, stations):
    wood = 'WharfTimberWrap'
    posts = []
    for j in range(stations[0], stations[-1]+1):
        # Keep the handrail outside the entire 340 cm strip. Both ends of
        # each coping follow the actual bend, including the short inner runs.
        top = tread(CREST, j, 2196)
        start, end = xy[j:j+2] - normal[j:j+2]*187*side
        along = end-start
        yaw = math.degrees(math.atan2(along[1], along[0]))
        length = math.hypot(*along)
        pos = (start+end)/2
        first = len(m.uvs)
        with m.frame((*pos, top), yaw):
            # A stone console under the overhanging cap. Bury the inner
            # shoulder in the existing masonry, clear of the dressed edge.
            outside = (
                (-20, -70), (-13, -70), (9, -32), (9, -19), (12, -15),
                (12, -8), (16, -7), (16, 10), (14, 12), (-14, 12),
                (-16, 10), (-16, -5), (-20, -8),
            )
            m.loft([[(x, side*y, z) for y, z in outside[::side]]
                    for x in (-length/2+.36, length/2-.36)], STONE,
                   top=FLAG, cap=FLAG)
            # A backing behind the open joints ties the caps into the kerb.
            m.box(STONE, (0, -8*side, -14), (length+2.2, 23, 27.6), solid=True)
            m.block((0, 0, -11), (length+.45, 30, 46))
            if j in stations:
                posts.append((*pos, top))
                m.box(FLAG, (0, 0, 17), (24, 24, 10), 1.65, solid=True)
                m.box(STONE, (0, 0, 24), (19, 19, 8), .95)
                m.box(wood, (0, 0, 62), (14, 14, 74), 1.2)
                m.box(wood, (0, 0, 98), (20, 20, 5), 1.15, solid=True)
                m.box(wood, (0, 0, 103), (16, 16, 8), 2.9)
                m.block((0, 0, 64), (15, 15, 85))
        shift_plate(m, first, .131*j, .047*j+.14*side)

    for i, (a, b) in enumerate(zip(posts, posts[1:])):
        first = len(m.uvs)
        run = math.dist(a[:2], b[:2])
        yaw = math.degrees(math.atan2(b[1]-a[1], b[0]-a[0]))
        with m.frame(a, yaw):
            def at(u, h):
                return (run*u, 0, h+(b[2]-a[2])*u)

            # Each diamond follows the rake. Shouldered uprights meet the
            # lower beam and the underside of the broad grip.
            for h, width in ((35, 9), (87, 13)):
                raked_wood(m, at(0, h), at(1, h), width, 10, solid=True)
            for u in (.18, .32, .68, .82):
                m.box(wood, at(u, 61), (5, 6, 48), .78)
            for u in (.32, .68):
                for h in (38, 84):
                    raked_wood(m, at(u, 61), at(.5, h), 5.4, 5)
        shift_plate(m, first, .15*i, .23*i+.12*side)


def clad_bank(cells, height):
    """Cover steep faces at either landscape triangulation, including the toe."""
    import numpy as np

    for west, east, north, south in ((179, 184, 79, 84), (204, 214, 85, 100),
                                     (175, 188, 144, 153)):
        field = height[504+north:505+south, 504+west:505+east]
        dy, dx = abs(np.diff(field, axis=0)), abs(np.diff(field, axis=1))
        rise = np.hypot(np.maximum(dx[:-1], dx[1:]), np.maximum(dy[:, :-1], dy[:, 1:]))
        cells[504+north:504+south, 504+west:504+east] |= rise > 100*math.tan(math.radians(18))


def bank_edges(m, height, cells, points):
    """Turn the two centimetres of raised stone down into the lower lane."""
    # Either terrain diagonal meets an exposed grid edge at this height.
    # Leave the interior joints alone and share each buried corner.
    heel = {}

    def bottom(point):
        if point not in heel:
            x, y = point
            heel[point], = m.points([((x-504)*100, (y-504)*100, height[y, x]-2)])
        return heel[point]

    for y in range(504+70, 504+150):
        for x in range(504+162, 504+228):
            if not cells[y, x]:
                continue
            corners = ((x, y), (x+1, y), (x+1, y+1), (x, y+1))
            for j, (dx, dy) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
                if cells[y+dy, x+dx]:
                    continue
                a, b = corners[j], corners[(j+1) % 4]
                if a in points and b in points:
                    m.face([points[a], bottom(a), bottom(b), points[b]], STONE)


def threshold(m, owner, course):
    """Keep the stone under the hinged leaves. Return round the eastern tea step."""
    if owner == 'BLD_D5_110':
        course(m, -234, 142, -230, 2, -.4, 1, depth=61, joint=.8)
        course(m, -4, 142, -532, -230, -.4, 2, depth=61, joint=.8)
    else:
        run = 291 if owner == 'BLD_D5_108' else 106
        course(m, -143, 143, -run, 2, -.4, 0, depth=55, joint=.8)


def moon_gate(m, course):
    """Seven shallow courses down to the round gate. Return west into the yard."""
    # Do not rely on the ground for the low end of the wall. One stone
    # sleeper carries both wings and all five stones of the original sill.
    m.box(STONE, (20680, 8950, 2074.8), (802, 121, 92), 1.0, solid=True)
    for x in (20430, 20930):
        m.box(FLAG, (x, 8950, 2115.45), (304, 137, 10.5), 1.6)
    breaks = (8609, 8649, 8689, 8729, 8769, 8809, 8849, 8907)
    for i, (a, b) in enumerate(zip(breaks, breaks[1:])):
        top = 2189-11*i if i < 6 else 2124.7
        course(m, 20568, 20792, a, b, top, i, depth=95, joint=.8)
        for x in (20552, 20808):
            m.box(STONE, (x, (a+b)/2, top-41), (32, b-a, 104), .9, solid=True)
            m.box(FLAG, (x, (a+b)/2, top+11), (35, b-a-.55, 8), 1.36, solid=True)

    # The descending side of the garden is the way back to the drying
    # tables. Keep the joints staggered where the turn changes direction.
    course(m, 20566, 20794, 8993, 9034, 2124.7, 2, depth=70, joint=.8)
    course(m, 20430, 20802, 9034, 9400, 2124, 3, depth=66, joint=.8)
    # Two courses at the same level carry a barrow into the drying yard.
    for i, top in enumerate((2116, 2106, 2096, 2096, 2086, 2072)):
        x = 20430-100*i
        course(m, x-100, x, 9080, 9350, top, 2+i, along_x=False, depth=70, joint=.8)


def shrine(m, course):
    """Build under the four feet, leaving the old flask and planter on the kerb."""
    m.box(STONE, (18150, 8148, 1741.7), (203, 204, 82), 1.1, solid=True)
    course(m, 17955, 18049, 8055, 8203, 1782.35, 0, along_x=False, depth=97, joint=.8)
    course(m, 17866, 17955, 8055, 8203, 1767, 1, along_x=False, depth=111, joint=.8)
    course(m, 18049, 18252, 8250, 8291, 1782.35, 3, depth=79, joint=.8)
    # The balustrade on the southern walk carries its own bench. Turn the
    # approach along that apron instead of dropping into the seam at its foot.
    course(m, 17690, 18047, 14465, 14533, 1822.8, 3, depth=62, joint=.8)


def landings(m, layout, course):
    seats = {r['id']: tuple(r['centerCm']) for r in layout['Connectives']}
    for key, point in (('CONN_D5_082', (20680, 8950, 2121)),
                       ('CONN_D5_118', (18150, 8150, 1803)),
                       ('CONN_D5_083', (20650, 14350, 2364)),
                       ('CONN_D5_084', (17950, 14590, 1817))):
        if seats[key] != point:
            raise ValueError(f'Check the footing of {key}')
    moon_gate(m, course)
    shrine(m, course)
    orchards(m, course)
    garden_seat(m, course)

    # The limestone podium on the arcade itself is 52.5 cm deep. Seat
    # its western end above the falling bank with a coursed foundation.
    apron = (20248, 21052, 14116, 14584, 2311.45, 2112)
    m.box(STONE, (20650, 14350, 2211.725), (804, 468, 199.45), 1, solid=True)
    for side in 'NWSE':
        running_bond(m, apron, side, False)


# (west, east, north, south, bed, buried heel), in cm. Each height is
# shared by the stone courses and all the stock borne on that terrace.
# Keep the lower return out of the two tea pitches and the upper return
# behind the reserved rectangle of the persimmon seller.
BEDS = {
    'Fork': (16667, 17028, 8669, 9098, 1743, 1660),
    'Root': (16696, 16858, 8816, 8984, 1755, 1672),
    'Lower': (16737, 17140, 9505, 9770, 1744, 1670),
    'Tall': (17402, 17678, 8865, 9418, 1801, 1695),
    'Carry': (17294, 17402, 8880, 9040, 1766, 1690),
    'Vine': (17670, 17811, 9418, 9700, 1884, 1750),
    'Shrine': (17665, 17846, 7633, 7985, 1740, 1650),
    'High': (18046, 18350, 8844, 9114, 2087, 1935),
    'Upper': (18350, 18608, 8840, 9046, 2101, 2010),
    'Bank': (18036, 18200, 8755, 8844, 2057, 1825),
    'North': (19820, 20110, 7910, 8204, 2074, 2000),
    'Greens': (20110, 20344, 7974, 8204, 2103, 2000),
    'Apron': (20453, 20559, 7660, 8009, 2136, 2000),
    'Brow': (20559, 20725, 7695, 7935, 2310, 2050),
    'Lip': (20559, 20725, 7935, 8088, 2300, 2050),
    'Gate': (20461, 20642, 9420, 9608, 2216, 2082),
    'Well': (20282, 20461, 9418, 9600, 2149, 2065),
    'Dry': (19830, 20249, 8752, 9080, 2100, 2030),
    'Screen': (20300, 20500, 10420, 10620, 2238, 2100),
}

# Carry over the soil binding from the city's other recessed tree pits.
EARTH = 'SoilWrap'


def abuts(box, side):
    """A return into an adjoining bed must stop at the party line."""
    west, east, north, south, *_ = box
    for a, b, c, d, *_ in BEDS.values():
        if min(east, b) > max(west, a):
            if (side == 'N' and north == d) or (side == 'S' and south == c):
                return True
        if min(south, d) > max(north, c):
            if (side == 'W' and west == b) or (side == 'E' and east == a):
                return True
    return False


def running_bond(m, box, side, cap):
    """Break each return on alternate corners, lapping over the adjacent run."""
    west, east, north, south, top, heel = box
    across = side in 'NS'
    start, end = (west, east) if across else (north, south)
    edge = {'N': north, 'S': south, 'W': west, 'E': east}[side]
    sense = 1 if side in 'NW' else -1
    cap_z = top+(4 if cap else 0)
    count = max(2, round((cap_z-heel)/23))
    high = (cap_z-heel)/count
    flush = abuts(box, side)
    corners = tuple(0 if abuts(box, edge) else -3.25 for edge in ('WE' if across else 'NS'))
    for i in range(count):
        # The jamb stones go through on alternate courses.
        first, last = corners if (i % 2 == 0) == across else (17.85, 17.85)
        span = end-start-first-last
        pieces = max(1, round(span/(64 if i else 80)))
        breaks = [0, *[(j+(.22 if i % 2 else -.22))/pieces
                       for j in range(1, pieces)], 1]
        for j, (a, b) in enumerate(zip(breaks, breaks[1:])):
            key = i*7+j*3+start
            length = (b-a)*span-.46
            mid = start+first+(a+b)*span/2
            width = 17.87 if flush else 21.4+key % 4*.72
            shoulder = edge+sense*(18-width/2)
            pos = (mid, shoulder) if across else (shoulder, mid)
            size = (length, width) if across else (width, length)
            z = cap_z-(i+.5)*high
            mat = FLAG if (key % 7 == 0 or cap and not i) else STONE
            m.box(mat, (*pos, z), (*size, high-.6), 1.18+key % 3*.42)


def bamboo_root():
    """Centre of the soil and the 4 cm of stem buried in it."""
    x0, x1, y0, y1, soil, _ = BEDS['Screen']
    return ((x0+x1)//2, (y0+y1)//2, soil-4)


def garden_seat(m, course):
    """Face the water from a shaded rest between the moon gate and house 109."""
    # Four 12 cm rises from the cobbles. The last course carries the
    # feet and stays clear across the whole length of the seat.
    for i, top in enumerate((2113, 2125, 2137, 2149, 2161)):
        x = 19980+i*50
        course(m, x, x+50 if i < 4 else 20300, 10420, 10620, top, i,
               depth=83, along_x=False, joint=.8)
    wood = 'WharfTimberWrap'
    with m.frame((20274, 10520, 2161), 0):
        # Three pairs of posts on stone pads. House the ends of the
        # arm rests in the rear uprights.
        for y in (-75, 0, 75):
            m.box(FLAG, (0, y, 4), (47, 15, 8), 1.4)
            for x in (-16, 16):
                m.box(wood, (x, y, 23), (8, 9, 32), .84)
            m.box(wood, (0, y, 38), (45, 10, 6), .85)
            m.block((0, y, 20), (42, 12, 40))
        for x in (-16.5, -5.5, 5.5, 16.5):
            m.box(wood, (x, 0, 44), (10.42, 183, 6), .8)
        m.block((0, 0, 44), (44, 183, 6))
        for y in (-81, 0, 81):
            m.box(wood, (18, y, 64), (7, 8, 35), .85)
        for z in (53, 76):
            m.box(wood, (17, 0, z), (8, 168, 7), .9)
        for mid in (-40, 40):
            for dy in (-23, -14, 14, 23):
                m.box(wood, (17, mid+dy, 64), (4, 4, 19), .5)
            for dy in (-14, 14):
                for z in (54, 75):
                    m.beam(wood, (17, mid+dy, 64), (17, mid, z), 3.4)
        m.box(wood, (16, 0, 82), (13, 180, 6), 1.2)
        m.block((16, 0, 66), (11, 174, 38))
        for y in (-83, 83):
            m.box(wood, (-16, y, 54), (6, 6, 17), .8)
            m.box(wood, (-3, y, 64), (39, 9, 6), .88)
            m.block((-3, y, 57), (39, 9, 20))


def orchards(m, course):
    """The terrace below the picking poles, the drying apron and eight tree seats."""
    for name, box in BEDS.items():
        x0, x1, y0, y1, top, heel = box
        w, d = x1-x0, y1-y0
        if name in ('Fork', 'Dry', 'Carry'):
            # Flat working areas take the weight of all feet of the ladder,
            # the sorting bench and drying rack. No high edging across the way.
            course(m, x0, x1, y0, y1, top, 4, depth=top-heel, joint=.65)
            for side in {'Fork': 'NWS', 'Dry': 'NWE', 'Carry': 'NWS'}[name]:
                running_bond(m, box, side, False)
            continue
        h = top-heel
        # Recess the backing behind flush end stones too. Where the
        # adjoining bed is lower, the exposed courses still show in relief.
        m.box(STONE, ((x0+x1)/2, (y0+y1)/2, top-h/2-.35), (w-3, d-3, h-.7))
        m.box(EARTH, ((x0+x1)/2, (y0+y1)/2, top-6), (w-19, d-19, 12), 1.1)
        m.block(((x0+x1)/2, (y0+y1)/2, top-h/2), (w, d, h))
        for side in 'NWSE':
            running_bond(m, box, side, True)

    # An open 2.2 m service passage from the landing between the pitches.
    # Rise in thirds from 1704 and return to the cobbles behind the fork.
    for i, (a, b, z) in enumerate(((8609, 8663, 1717), (8663, 8722, 1730),
                                  (8722, 9098, 1743), (9098, 9165, 1730),
                                  (9165, 9225, 1720))):
        course(m, 17028, 17248, a, b, z, i, depth=72, joint=.65)
