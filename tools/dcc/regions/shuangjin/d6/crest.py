"""Stonework above the shrine, in sill-local and street-world cm."""

from __future__ import annotations


# Design, offset from sill (positive Y into the house), local yaw.
# The low side blocks are part of the street. Place the fittings on
# the same finished planes used for the stonework and its UBX below.
WORK_BAYS = {
    'BLD_D6_034': (
        ('Wishes', 1, (-221, -65, -.4), 0),
        ('Paper', 6, (372, 247, 8), 90),
    ),
    'BLD_D6_035': (
        ('TeaSeat', 2, (-221, -81, -.4), 0),
        ('Rinse', 7, (347, 183, 11), 90),
    ),
    'BLD_D6_036': (('Shoes', 3, (203, -80, -.4), 0),),
    'BLD_D6_037': (
        ('Shavings', 4, (-249, -154, -.4), 0),
        ('Stock', 5, (-428, 165, 23), -90),
    ),
}


MASONRY = "CanalMasonryWrap"
CAP = "StoneWrap"


def _ashlar(m, x, y, z, length, width, height, key, *, coping=False):
    """Pointed arrises and a raked joint under the lip of each worn cap."""
    a, b = length/2, width/2
    wear = (1.4, 2.6, 1.8, 3.3, 1.1, 2.2, 1.5)
    r, s, t, u = (wear[(key+2*i) % len(wear)] for i in range(4))

    def course(dz, inset, scale):
        w, d = a-inset, b-inset
        return [(x+i, y+j, z+dz) for i, j in (
            (-w+r*scale, -d), (w-s*scale, -d), (w, -d+s*scale),
            (w, d-t*scale), (w-t*scale, d), (-w+u*scale, d),
            (-w, d-u*scale), (-w, -d+r*scale))]

    m.loft([course(0, 1, .95), course(1.2, 0, 1.1),
            course(height-1.8, .18, 1.6), course(height, 1.85, 1.3)],
           MASONRY, top=CAP if coping else MASONRY)


def _seawall(m, length, openings, seed):
    # Stagger each bed joint across the previous course. Leave the two
    # narrow washouts open under their lintels all the way through.
    parts = list(zip((0, *(u+27 for u in openings)), (*(u-27 for u in openings), length)))
    for start, end in parts:
        span = end-start
        m.block(((start+end)/2, 0, -14), (span, 51, 156))
        m.box(MASONRY, ((start+end)/2, 0, -38), (span, 50, 108))
        # Recessed core behind the individual blocks. The visible depth
        # of the wall changes by course, down to a wider lower foot.
        m.box(MASONRY, ((start+end)/2, 0, 34), (span-3, 45, 57))
        for row, (bottom, height) in enumerate(((-14, 26), (12, 25), (37, 26))):
            n = max(1, round(span/(87 if row != 1 else 75)))
            cuts = [start]
            for j in range(1, n):
                adjust = (12 if (row+seed) % 2 else -12) + (j*7+seed) % 11
                cuts.append(start+j*span/n+adjust)
            cuts.append(end)
            for j, (a, b) in enumerate(zip(cuts, cuts[1:])):
                phase = seed+5*row+3*j
                _ashlar(m, (a+b)/2, (phase % 5-2)*.36, bottom, b-a-.55,
                        56-2*row+.6*(phase % 4), height, phase)
    for x in openings:
        m.box(MASONRY, (x, 0, -36), (54, 53, 116), 1, solid=True)
        _ashlar(m, x, 0, 22, 54, 54, 9, seed, coping=True)
        m.block((x, 0, 26.5), (54, 53, 9))

    def cap(a, b, j):
        h = (13, 15, 14, 11, 16)[(seed+j) % 5]
        _ashlar(m, (a+b)/2, 0, 63, b-a-.36, 59, h, seed+j, coping=True)
        m.block(((a+b)/2, 0, 63+h/2), (b-a, 58, h))

    # A single longer cap bears on the blocks on both sides of an opening.
    x0 = 0
    for i, center in enumerate((*openings, length+61)):
        end = center-61
        count = max(1, round((end-x0)/105))
        for j in range(count):
            cap(x0+(end-x0)*j/count, x0+(end-x0)*(j+1)/count, i+3*j)
        if center < length:
            cap(end, center+61, i+5)
        x0 = center+61


def seawall(m):
    """A broken line of low stone tracing the seaward side of the rising walk."""
    # Keep the original cliff rail at 125 and the direct view out of the
    # shrine lane. The gaps give access to both ends of the lookout bank.
    for i, (x, y, z, angle, length, slots) in enumerate((
            (10570, 25685, 2485, -2.1, 408, (139,)),
            (10977, 25670, 2513, -2.1, 369, ()),
            (11344, 25657, 2541, -1.85, 321, (175,)),
            (11664, 25646, 2569, -1.2, 273, ()),
            (12029, 25637, 2597, -.7, 232, ()),
            (12558, 25633, 2625, .95, 446, (282,)))):
        with m.frame((x, y, z), angle):
            _seawall(m, length, slots, i)


def step_box(m, a, b, front, back, half, top, drop):
    """Seat an uphill UBX exactly at the visible riser on a curving walk.

    Keep the overlap under the next (level or higher) slab. A rectangular
    run centred on the chord of the curve overhangs the *lower* tread.
    """
    from mathutils import Vector
    origin = Vector((*a, top))
    along = Vector((-front[1], front[0], 0))
    across = Vector((-front[0], -front[1], 0))
    delta = Vector((*(b-a), 0))
    far = Vector((*back, 0))
    if delta.dot(along) <= 0:
        raise ValueError("Reversed crest step")
    length = delta.dot(along)+half*abs(far.dot(along))+2
    width = half+abs(delta.dot(across))
    m.hulls.append([origin+along*u+across*v+Vector((0, 0, dz))
                    for dz in (drop, 0) for u, v in
                    ((0, -width), (length, -width), (length, width), (0, width))])


def apron(m, lot, course):
    """Bond the lower stone to the sill and bridge the last diagonal to the kerb."""
    sill = m.row['sockets']['Sill_'+lot['id']]
    # Carry the dressed face under the threshold by 25 mm. At a flush
    # edge the eased arris drops away before reaching the sill socket.
    joint = 2.5
    with m.frame(sill, lot['yawDeg']):
        if lot['id'] == 'BLD_D6_034':
            # Folded shutters facing the turn. Carry the worn joint around
            # the outside of the curve and into the western gutter stone.
            # Side bed for the sloping paper frames. Its eastern end
            # stops short of the shutter sill round the corner.
            course(m, 310, 423, 92, 381, 8, 2, along_x=False, depth=38)
            course(m, -292, 292, -84, joint, -.4, 1, depth=42)
            for i, (a, b, end) in enumerate(((-292, -139, 104), (-139, 0, 122),
                                             (0, 139, 140), (139, 292, 160))):
                course(m, a, b, -end, -84, -.4, i, depth=48)
            return
        if lot['id'] == 'BLD_D6_036':
            # Start beyond the cairn. A shorter western cheek leaves a
            # passage behind it, clear of the two hinged leaves.
            course(m, -276, 276, -143, joint, -.4, 2, depth=54)
            for i, (a, b, end) in enumerate(((-276, -158, 204), (-158, -56, 225),
                                             (-56, 61, 247), (61, 162, 266), (162, 229, 283))):
                course(m, a, b, -end, -143, -.4, i, depth=54)
            return
        if lot['id'] == 'BLD_D6_035':
            # Rinsing block outside the tea-room window, keeping the
            # edge below the lowest crown of the tree along the bank.
            course(m, 315, 379, 72, 294, 11, 3, along_x=False, depth=43)
            course(m, -293, 293, -254, joint, -.4, 0, depth=72)
            course(m, -154, 168, -466, -254, -15.4, 1, depth=72)
            # Windward cheek at the tea seat. Finish the lower corner
            # with two returns stepping down to the west.
            course(m, -289, -154, -342, -254, -.4, 1, depth=65)
            course(m, 168, 293, -306, -254, -15.4, 2, depth=72)
            course(m, 168, 293, -352, -306, -23.4, 3, depth=72)
            course(m, 168, 293, -426, -352, -30.5, 4, depth=72)
            return
        if lot['id'] != 'BLD_D6_037':
            raise ValueError("Missing sill return for "+lot['id'])
        # A high dry sleeper for bundled timber, on the uphill side.
        # Keep the first 28 cm back from the corner for the post foot.
        course(m, -484, -372, 28, 302, 23, 4, along_x=False, depth=49)
        # The south court has a long dry ledge for trays. Turn the
        # upper shelf around its corner and land on the lower crest run.
        course(m, -344, 340, -262, joint, -.4, 1, depth=68)
        course(m, -179, 178, -470, -262, -15.4, 0, depth=65)
        course(m, -344, -179, -412, -262, -.4, 2, depth=58)
        course(m, 178, 340, -342, -262, -15.4, 3, depth=68)
        course(m, 178, 340, -470, -342, -28.4, 4, depth=68)
