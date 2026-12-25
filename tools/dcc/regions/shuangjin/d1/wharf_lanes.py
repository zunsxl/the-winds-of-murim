"""Fitted stone and timber between the slip, ferry landing and tally court.

All dimensions in cm. The two market crossings each have a continuous
collision bed under the mitred flags. Terminate the ramps on the original
street beds, clear of the freight pier pitches and the bridge planks.
"""
from itertools import pairwise
from math import ceil, hypot

from .garden_sites import footings
from .slipway import _panel
from .stock_sites import DATUM, PAD


# Along, across, top. For north/south runs the section frame is turned
# 90 degrees, so that increasing station follows +Y and offsets follow -X.
SHIPWRIGHT = (
    (-26310, 11930, 216.4), (-26000, 11920, 216.7), (-25225, 11530, 219.6),
    (-23000, 11945, 216.8), (-21100, 11950, 216.7), (-19700, 11992, 218.5),
    (-19512, 11998, 218.1), (-19450, 12000, 215.6),
)
RIB_WALK = (
    (-19150, 12005, 215.5), (-17350, 11990, 216.4), (-14700, 12035, 215.7),
    (-13450, 12245, 216.0), (-11000, 12431, 214.4), (-8550, 12431, 214.3),
    (-7660, 12431, 235.4),
)
FERRY_WEST = ((-15716, -7525, 193.5), (-14400, -7550, 201.6), (-12631, -7469, 235.4))
FERRY_EAST = ((-12231, -7462, 235.4), (-10400, -7480, 225.8), (-9064, -7440, 233.8))
TALLY_NORTH = ((-4578, 12435, 220.4), (-3200, 12465, 213.7), (-2940, 12523, 212.6))
TALLY_SOUTH = ((-2560, 12608, 212.6), (-2040, 12725, 211.9),
               (-900, 12863, 211.4), (155, 12870, 208.5))
CHANDLER_WEST = ((-14018, -2807, 201.9), (-13300, -2750, 207.8), (-12755, -2750, 212.6))
CHANDLER_EAST = ((-12375, -2757, 212.6), (-11525, -2790, 218.7), (-10245, -2815, 226.6))


def _bed(m, stone, a, b, center, half, surface):
    """Cut the subgrade in short rectangular slabs as it turns the corner.

    Each bounding box is a real piece of stone. Keeping the bearing under
    the projecting corner closes the narrow gaps beside the entrance steps.
    """
    pieces = max(1, ceil(abs(center(b)-center(a))/7.5))
    slope = (surface(b)-surface(a))/(b-a)
    for j in range(pieces):
        first, last = (a+(b-a)*i/pieces for i in (j, j+1))
        lo, hi = sorted((center(first), center(last)))
        sides = lo-half, hi+half
        _panel(m, stone, (first, last), lambda _: sides, lambda u: surface(u)-.84, 43, 0, 0)
        walk = [(u, sides[i], surface(u)-.21) for u, i in (
            (first, 0), (last, 0), (last, 1), (first, 1))]
        m.hulls.append([(x+30*slope, y, z-30) for x, y, z in walk]+walk)


def _course(m, ends, center, surface, half, phase, pave, stone, wood, *, drains):
    """Break the bond either side of cart centre. Shoulder grates sit in a dark cut."""
    a, b = ends
    _bed(m, stone, a, b, center, half, surface)

    def flag(lo, hi, material, lift=0, start=a, stop=b):
        _panel(m, material, (start, stop), lambda u: (center(u)+lo, center(u)+hi),
               lambda u: surface(u)+lift, 9, .72)

    clear = half - (31 if drains else 19)
    joints = ((-.43, .32), (-.65, -.11, .57), (-.26, .55), (-.5, .11, .7), (-.62, .26))
    cuts = (-clear, *(j*clear for j in joints[phase % len(joints)]), clear)
    for left, right in pairwise(cuts):
        flag(left, right, pave)
    for side in (-1, 1):
        left, right = sorted((side*half, side*clear))
        if drains and phase % 13 == (5 if side > 0 else 10):
            step = (b-a)/9
            for i in range(9):
                flag(left, right, wood, -.2, a+i*step, a+(i+1)*step-1.4)
        else:
            flag(left, right, stone, -.26)


def _strip(m, knots, width, phase, pave, stone, wood, *, drains=True):
    for (u, v, z), (end, offset, level) in pairwise(knots):
        def center(x):
            return v+(offset-v)*(x-u)/(end-u)

        def top(x):
            return z+(level-z)*(x-u)/(end-u)

        # The sections are sheared in plan. Preserve the perpendicular
        # clear width on the diagonal runs, including both mitres.
        half = width/2 * hypot(1, (offset-v)/(end-u)) + 3
        count = max(1, round((end-u)/(83 if drains else 77)))
        for i in range(count):
            a, b = (u+(end-u)*j/count for j in (i, i+1))
            # Keep the full diagonal section through both turns around
            # the drying racks before returning to the narrower straight.
            outer = max(half, 194) if knots is SHIPWRIGHT and a < -25145 else half
            _course(m, (a, b), center, top, outer, phase, pave, stone, wood, drains=drains)
            phase += 1


def _junction(m, half, pave, stone, wood):
    """The center drain and the four mitred borders are level with the wheel path."""
    m.box(stone, (0, 0, -24.7), (2*half, 2*half, 46.5))
    m.block((0, 0, -18.12), (2*half+.1, 2*half+.1, 36))
    for turn in range(4):
        with m.frame((0, 0, 0), 90*turn):
            for course, (a, b) in enumerate(pairwise((38, 55, half*.55, half-22, half))):
                n = (1, 2, 3, 4)[course]
                for j in range(n):
                    def fan(x):
                        return x*(2*j/n-1), x*(2*(j+1)/n-1)
                    _panel(m, stone if course in (0, 3) else pave, (a, b), fan, lambda x: 0, 12)
    for i in range(-4, 5):
        m.box(wood, (0, i*8.44, -4.14), (75, 7.3, 8), .45)


def _stocks(m, stone, wood):
    """An apron of edge-set sleepers between two dressed drain channels.

    Foundation wood stays below the seams. The outer flag course carries
    the feet of the shear legs without adding a step at the stone arris.
    """
    length, width = PAD
    end, edge = length/2, width/2
    with m.frame(DATUM, 90):
        m.box(stone, (0, 0, -21.74), (length, width, 42))
        m.block((0, 0, -16.18), (length, width, 32))

        def course(a, b, left, right, material, drop=0):
            _panel(m, material, (a, b), lambda _: (left, right), lambda _: drop,
                   14, .83, .32)

        # Stop each run against the two end sills and stagger the scarf cuts.
        for i in range(36):
            left = (i-18)*27
            ends = (-992, -615+(i*137 % 301), -211+(i*63 % 276),
                    315+(i*125 % 256), 992)
            for a, b in pairwise(ends):
                course(a, b, left, left+27, wood)
        for side in (-1, 1):
            course(*sorted((side*992, side*end)), -486, 486, wood)
            for j in range(19):
                a, b = -end+110*j, -end+110*(j+1)
                course(a, b, *sorted((side*513, side*edge)), stone)
                limits = sorted((side*486, side*513))
                if (j+side) % 4 == 0:
                    for k in range(10):
                        course(a+11*k, a+11*k+9.7, *limits, wood, -.45)
                else:
                    course(a, b, *limits, stone, -.35)


def lanes(m, pave, stone, wood):
    _stocks(m, stone, wood)
    footings(m, stone)
    with m.frame((0, 0, 0), 90):
        _strip(m, SHIPWRIGHT, 340, 2, pave, stone, wood)
        _strip(m, RIB_WALK, 360, 3, pave, stone, wood)
        _strip(m, TALLY_NORTH, 276, 1, pave, stone, wood, drains=False)
        _strip(m, TALLY_SOUTH, 276, 4, pave, stone, wood, drains=False)
    for phase, knots in enumerate((CHANDLER_WEST, CHANDLER_EAST)):
        _strip(m, knots, 300, phase, pave, stone, wood)
    for phase, knots in enumerate((FERRY_WEST, FERRY_EAST)):
        _strip(m, knots, 360, phase+4, pave, stone, wood, drains=False)
    with m.frame((-12565, -2750, 212.6), 0):
        _junction(m, 190, pave, stone, wood)
    # The bridge stone occupies Y -7370 to -7150 at 241. The last 110 cm
    # of the crossing slip beneath it, leaving a single 5.6 cm step.
    with m.frame((-12431, -7460, 235.4), 0):
        _junction(m, 200, pave, stone, wood)
    # Continue the two quay heads into the ferry road. The sill at the
    # canal store leaves room for a handcart coming down the eastern neck.
    with m.frame((0, 0, 0), 90):
        _strip(m, ((-8430, 14100, 202.8), (-7710, 14080, 205.9)),
               368, 7, pave, stone, wood, drains=False)
        _strip(m, ((-8430, 10400, 225.3), (-7650, 10380, 224.6)),
               342, 5, pave, stone, wood, drains=False)
    # Small turning fans beyond the last stations of the two old quays.
    _strip(m, ((-15915, -26390, 192.8), (-15390, -26400, 193.4)),
           324, 0, pave, stone, wood, drains=False)
    _strip(m, ((-13936, 8975, 202.2), (-13525, 8980, 205.6)),
           494, 3, pave, stone, wood, drains=False)


# Surveyed from the outer door line to the near wheel course. A low single
# heel puts the sill behind the rise, even where the running bed is higher.
# Entries are length and height change in the local frame of the doorway.
APRONS = {
    71: (193, 1), 72: (371, 4), 73: (344, 5), 74: (277, 8), 75: (570, 7),
    76: (176, 1), 77: (143, 1), 78: (386, 7), 79: (205, 3), 80: (158, 3),
    81: (360, 1), 82: (101, 0), 83: (170, 6), 84: (200, 6), 85: (176, 0),
    86: (63, 5), 87: (83, 7), 88: (224, 2), 89: (76, 2), 90: (438, -4),
    91: (454, -2), 92: (81, 5), 93: (241, 0), 94: (168, -2), 95: (177, -1),
    96: (262, 0), 97: (398, -3), 98: (213, -1), 99: (134, 6), 100: (92, 6),
    101: (326, -1), 102: (163, -1), 103: (136, 0), 104: (135, 0), 105: (116, 0),
    106: (158, 5), 107: (136, 6), 108: (79, -1), 109: (270, -1), 110: (181, -2),
    111: (540, -4), 112: (331, 6), 113: (91, 5), 114: (114, 15), 115: (250, 16),
    116: (364, 2), 117: (199, 5), 118: (214, 1), 119: (83, 0), 120: (280, -2),
    121: (213, 6), 122: (379, -1), 123: (319, 6), 124: (98, 5), 125: (378, -1),
    126: (220, -1), 127: (385, -4), 128: (331, -2), 129: (181, -1), 130: (96, 8),
    131: (164, 5), 132: (296, -4), 133: (211, -1), 134: (340, -1), 135: (91, 5),
    136: (244, 12), 137: (66, 2), 138: (338, 4),
}


def threshold(m, key, pave, stone):
    """An ashlar heel, then alternating headers to the lane. Rise clear of the doorway."""
    number = int(key[-3:])
    distance, rise = APRONS[number]
    # The timber boards of the kit project 52 cm. Carry the full door sweep
    # on one stone and continue the collision below the three toe blocks.
    # A narrower run between the hemp coil and the fish baskets on
    # North Shipyard Cross. Keep a clear 224 cm through the pinch.
    half = 112 if number == 75 else 132
    m.box(stone, (0, -26, -17.32), (2*half, 53, 34), .25, solid=True)
    count = max(1, round((distance-52)/58))
    for j in range(count):
        a, b = (52+(distance-52)*i/count for i in (j, j+1))
        # Take a rising grade early and a falling grade late so the top
        # of each toe stone clears the neighbouring landscape triangles.
        t = (j+1)/count
        step = rise * (1-(1-t)**2 if rise > 0 else t*t)
        m.box(stone, (0, -(a+b)/2, step-20.04), (2*half, b-a, 38))
        m.block((0, -(a+b)/2, step-17.76), (2*half, b-a, 34))
        cuts = ((-half, -44, 64, half), (-half, -88, 5, half),
                (-half, -80, 79, half), (-half, -17, half))[(number+j) % 4]
        for l, r in pairwise(cuts):
            m.box(pave, ((l+r)/2, -(a+b)/2, step-6.66), (r-l-.5, b-a-.52, 12), .68)
