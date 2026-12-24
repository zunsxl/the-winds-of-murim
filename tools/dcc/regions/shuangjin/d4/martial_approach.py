"""The public stair and raised walk at the Martial Hall, in world cm.

East is up the stair. The outer sill of the landmark carries the last part
of the walk, so the street stops at its exposed edge. The two side returns
meet the first full-height landscape cell beyond the old plaza tiles.
"""

from math import ceil


ASHLAR = 'StoneWrap'
WALL = 'CanalMasonryWrap'
FLAG = 'CurvedFlagstoneClamp'
# The uninterrupted fifth stone in T_SJ_CurvedFlagstone.
DRESSED = FLAG, (402.5/2048, 798.5/2048, 1646.5/2048, 970.5/2048)
AXIS = 9200
HEAD = 9782
TREAD = 38
HALF = 192
# Stagger the bed joints, keeping the widest stones on the worn centreline.
BONDS = ((108, 276), (178,), (92, 262), (202,), (124, 296),
         (187,), (113, 258), (209,), (98, 286))
RISES = len(BONDS)
FIRST = HEAD - (RISES - 1) * TREAD


def _box(m, mat, x0, x1, y0, y1, base, top, bevel=0):
    centre = ((x0+x1)/2, (y0+y1)/2, (base+top)/2)
    size = (x1-x0, y1-y0, top-base)
    if mat is None:
        m.block(centre, size)
    else:
        m.box(mat, centre, size, bevel)


def _ring(x0, x1, y0, y1, z, cut=0):
    return [(x, y, z) for x, y in ((x0+cut, y0+cut), (x1-cut, y0+cut),
                                  (x1-cut, y1-cut), (x0+cut, y1-cut))]


def _cap(m, x, y0, y1, top, rise, joints):
    """A header on the first course, staggered cross stones above it."""
    bond = (0, *joints, y1-y0)
    for i, (left, right) in enumerate(zip(bond, bond[1:])):
        # The dressed stone is long enough for each block. Vary the cut along
        # the grain and alternate the face without flipping the normal map.
        y, end = y0+left, y0+right
        turn = -1 if i % 2 else 1
        u = .44 + .12 * ((x + i*7) % 11) / 10
        face = _ring(x, x+TREAD, y, end, top, .65)
        uv = [(u + turn*(v-(y+end)/2)*.0021, .568 - turn*(s-x-TREAD/2)*.0021)
              for s, v, _ in face]
        # Keep the dressed face down to the bed joint, with a small undercut
        # below the nosing. The square heel runs into the next course.
        m.loft([_ring(x+.65, x+TREAD, y, end, top-rise-.6),
                _ring(x+.65, x+TREAD, y, end, top-4.5),
                _ring(x, x+TREAD, y, end, top-3.7),
                _ring(x, x+TREAD, y, end, top-.65), face],
               DRESSED, top=FLAG, top_uv=uv)


def _cheek(m, y, floor, sill, rise):
    """Two sloping capstones on a continuous dressed side, flush at the head."""
    start = FIRST-24
    low = floor + rise + 4
    def line(x):
        return low + (sill-low)*(x-start)/(HEAD-start)

    def ramp(a, b, half, offset, centre=y):
        return [(x, centre+v*half, line(x)+offset)
                for x, v in ((a, -1), (b, -1), (b, 1), (a, 1))]
    # Bed the inside face against every tread. Only the outer face has a lip.
    seat = y - 1 if y > AXIS else y + 1
    m.loft([_ring(start, HEAD, seat-16, seat+16, floor-30),
            ramp(start, HEAD, 16, -12, seat)], WALL)
    for a, b in ((start, FIRST+3*TREAD), (FIRST+3*TREAD, HEAD)):
        m.loft([ramp(a, b, 17, -12), ramp(a, b, 17, -.75),
                ramp(a+.75, b-.75, 16.25, 0)], DRESSED)
    # Keep the collision parallel to the rake. A vertical extrusion would
    # shear the eight corners and no longer be a valid oriented UBX.
    surface = ramp(start, HEAD, 17, 0)
    shift = 36 * (sill-low)/(HEAD-start)
    m.hulls.append([(x+shift, v, z-36) for x, v, z in surface] + surface)
    _box(m, None, start, FIRST, seat-16, seat+16, floor-30, low-12)


def _stair(m, floor, sill):
    rise = (sill-floor)/RISES
    if not 0 < rise <= 18:
        raise ValueError('Remeasure the Martial Hall stair at the new grade')
    a, b = AXIS-HALF, AXIS+HALF
    for i, joints in enumerate(BONDS):
        x = FIRST + i*TREAD
        top = floor + rise*(i+1)
        _box(m, WALL, x, x+TREAD, a, b, floor-30, top-rise-.6)
        _box(m, None, x, x+TREAD, a-32, b+32, floor-30, top)
        _cap(m, x, a, b, top, rise, joints)
    for side in (-1, 1):
        _cheek(m, AXIS+side*(HALF+17), floor, sill, rise)


def _flags(m, x0, x1, y0, y1, base, top):
    """Keep paving at street scale even on narrow cuts and corner returns."""
    _box(m, None, x0, x1, y0, y1, base, top)
    _box(m, WALL, x0, x1, y0, y1, base, top-16)
    nx = ceil((x1-x0)/370)
    ny = ceil((y1-y0)/360)
    for i in range(nx):
        a, b = (x0+(x1-x0)*k/nx for k in (i, i+1))
        for j in range(ny):
            c, d = (y0+(y1-y0)*k/ny for k in (j, j+1))
            cap = _ring(a, b, c, d, top)
            uv = [(.006 + (x-a)/380, .994 - (y-c)/370) for x, y, _ in cap]
            m.loft([_ring(a, b, c, d, top-16), cap], ASHLAR, top=FLAG, top_uv=uv)


def _retaining_wall(m, x, y0, y1, floor, sill):
    """Continuous foot, recessed grey facing and individually jointed coping."""
    _box(m, None, x, x+TREAD, y0, y1, floor-38, sill)
    _box(m, WALL, x+4, x+TREAD, y0, y1, floor-38, sill-18)
    _box(m, ASHLAR, x, x+4, y0, y1, floor-20, floor+15)
    _box(m, ASHLAR, x, x+9, y0, y1, floor+15, floor+21, 1.1)
    if x == HEAD:
        n = ceil((y1-y0)/132)
        caps = [(x, y0+(y1-y0)*i/n, y0+(y1-y0)*(i+1)/n) for i in range(n)]
    else:
        # Corbel out at the two ends of the niche. The short recessed cap
        # clears the back of the mane without pinching either column base.
        caps = [(9786, y0, 8818), (9798, 8818, 8912), (9786, 8912, y1)]
    for face, a, b in caps:
        _box(m, ASHLAR, face+2, x+8, a, b, sill-23, sill-18, .9)
        _box(m, DRESSED, face, x+TREAD, a, b, sill-18, sill, .75)
        if face < x:
            _box(m, None, face, x, a, b, sill-18, sill)


def martial_approach(m, link, floor, seam):
    """Join the last low plaza flags, the statue and the landmark foundation."""
    sill = m.row['sockets']['Sill_LM_MartialHall']
    if (tuple(sill) != (10050, AXIS, 950) or tuple(link['centerCm']) != (9400, AXIS, 798)
            or tuple(link['halfCm']) != (1100, 1600) or abs(seam-9766-2/3) > .01):
        raise ValueError('Remeasure the Martial Hall forecourt and its returns')
    top = sill[2]
    _stair(m, floor, top)

    # Step the face back behind CONN_D4_052. The guardian's 100 × 145 cm
    # granite foot bears at 822 cm, below the landing and above the court.
    for a, b, front in ((7600, 8766, HEAD), (8766, 8934, 9812),
                        (8934, AXIS-HALF, HEAD), (AXIS+HALF, 10800, HEAD)):
        _flags(m, seam, front, a, b, floor-38, floor)
        _retaining_wall(m, front, a, b, floor, top)
        _flags(m, front+TREAD, 9991, a, b, floor-38, top)
    _box(m, WALL, 9684, 9812, 8766, 8934, floor-24, 811)
    _box(m, ASHLAR, 9681, 9812, 8766, 8934, 811, 822, .85)
    _box(m, None, 9681, 9812, 8766, 8934, floor-24, 822)

    # Match the stepped outline of the landmark. Its thin central wearing
    # stone has its own visible surface at 950 and a buried hull at 945.
    _flags(m, HEAD+TREAD, 9978, AXIS-HALF, AXIS+HALF, floor-38, top)
    for a, b in ((AXIS-HALF, 9040), (9360, AXIS+HALF)):
        _flags(m, 9978, 9991, a, b, floor-38, top)
    # Continue the street's own collision 1 cm beyond the sill socket,
    # including the last 4 cm under the timber threshold.
    _box(m, None, 9978, sill[0]+1, 9040, 9360, 910, top-.4)

    # Follow the last metre of the H16 cut and the metre of stone cladding
    # beyond it. Drop the outer flags 3 cm to meet the low corners.
    for a, b in ((7600, 7850), (10550, 10800)):
        _flags(m, 9991, 10500, a, b, floor-38, top)
    for a, b, drop in ((7600, 7700, 3), (7700, 7850, 0),
                       (10550, 10700, 0), (10700, 10800, 3)):
        _flags(m, 10500, 10700, a, b, floor-38, top-drop)
