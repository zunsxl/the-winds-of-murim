"""D3 forecourts between the east guild walk and the five street doors.

Local X follows the building. Distances outwards from the sill are positive
in the setting-out schedule, so the four corners of a course are at -Y.
Dimensions are centimetres. Elevations are relative to the finished floor.
"""

from __future__ import annotations

MASONRY = "CanalMasonryWrap"
SLATE = "StoneWrap"
WOOD = "WharfTimberWrap"

# Left and right jamb offsets, near and far courses, finished height.
# Keep the final course below the camber of the road. Its outer end
# is tucked beneath the existing kerb, including at the skew crossings.
COURSES = {
    "BLD_D3_059": (
        (-301, 318, 52, 205, 0),
        (-144, 160, 205, 372, -4.5),
        (-144, 160, 372, 564, -8),
        (-144, 160, 564, 732, -13),
        (-144, 160, 732, 784, -21),
    ),
    "BLD_D3_060": (
        (-418, 397, 52, 96, 0),
        (-418, 397, 96, 184, 9.5),
        (-387, 348, 184, 304, 14.5),
        (-176, 152, 304, 512, 14.5),
    ),
    "BLD_D3_061": (
        (-382, 416, 52, 150, 0),
        (-282, 345, 150, 258, -8.5),
        (-167, 143, 258, 338, -13),
        (-167, 143, 338, 400, -18),
    ),
    "BLD_D3_062": (
        (-230, 227, 52, 104, 0),
        (-263, 283, 104, 232, 3),
        (-136, 136, 232, 525, 1.5),
    ),
    "BLD_D3_063": (
        (-345, 364, 52, 123, 0),
        (-301, 332, 123, 291, 12.5),
        (-124, 146, 291, 413, 12.5),
    ),
}


def _lane_joint(m):
    """Scribe the courier's last stretcher to the diagonal lane below."""
    # The visible kerb crosses y = -621 - .244*x. Run each tail a little
    # beneath that stone. Only the lower bed continues the full rectangle.
    m.block((0, -596, -19.5), (272.06, 142.06, 42))
    m.box(MASONRY, (0, -596, -20), (272, 142, 42))
    for a, b in ((-136, -82), (-82, -24), (-24, 26), (26, 87), (87, 136)):
        def ring(s, z):
            lo, hi = a+s, b-s
            return [(lo, -632-.244*lo+s, z), (hi, -632-.244*hi+s, z),
                    (hi, -525-s, z), (lo, -525-s, z)]
        m.loft((ring(.34, -20), ring(.34, .88), ring(.89, 1.5)), SLATE)


def _rill(m, x, near, far, z, spans):
    """Grey stone gutter and a shallow groove, with lapped timber covers."""
    run = far - near
    middle = -(near+far)/2
    m.box(MASONRY, (x, middle, z-19), (27, run, 32), .55)
    m.block((x, middle, z-18.15), (27, run+.04, 36))
    for side in (-1, 1):
        for i in range(spans):
            y = -near - run*(i+.5)/spans
            m.box(SLATE, (x+side*10, y, z-6), (7, run/spans-.42, 12), .6)
    for u in (.19, .74):
        for j in (-1, 0, 1):
            y = -near-u*run+j*4.4
            m.box(WOOD, (x, y, z-1.5), (14.8, 3.9, 3), .28)


def _end_stones(m, x, a, b, z, length):
    """Two fitted noses at the outside of a loading platform."""
    for y in (a, b):
        m.box(MASONRY, (x, -y, z-15), (length, 24, 28), 1.0)
        m.box(SLATE, (x, -y, z-1), (length+4, 26, 6), .9)
        m.block((x, -y, z-14), (length+4, 26, 32))


def forecourt(m, lot, course):
    key = lot["id"]
    # The moving leaf crosses the sleeper between the kit's stone apron
    # (-52..0) and the first floor board (+18). Keep the bearing below
    # both surfaces, including the long east pocket of the warehouse.
    width = 372 if key == "BLD_D3_060" else 320
    m.box(SLATE, (0, -16, -15.5), (width, 72, 30), solid=True)
    if key in ("BLD_D3_059", "BLD_D3_062"):
        # Back the open board joints across the full work area. The
        # original kit and its walkable collision are shared elsewhere.
        half_width, half_depth = lot["footprintCm"][2]
        m.box(WOOD, (0, half_depth, -2.8), (2*half_width-40, 2*half_depth-34, 4.2))
    for i, (a, b, near, far, z) in enumerate(COURSES[key]):
        course(m, a, b, -far, -near, z, i+int(key[-1]), depth=42, joint=.55)
    if key == "BLD_D3_059":
        # Drop the gutter with the walk, behind the manifest clerk's desk.
        for i, (_, _, near, far, z) in enumerate(COURSES[key][1:4]):
            _rill(m, -157.5, near, far, z+.35, 2+i%2)
    elif key == "BLD_D3_060":
        # Wide staging space for a pair of chests and the porters' turn.
        _rill(m, -189.5, 304, 472, 14.8, 3)
        _end_stones(m, -406, 208, 289, 14.5, 34)
    elif key == "BLD_D3_061":
        _end_stones(m, 368, 175, 237, -8.5, 42)
    elif key == "BLD_D3_062":
        _lane_joint(m)
    elif key == "BLD_D3_063":
        _rill(m, 159.5, 291, 363, 12.65, 1)
