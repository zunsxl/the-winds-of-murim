"""Sandalwood and plum tea on the two D6 headlands, in pitch-local cm."""

from __future__ import annotations

import math

WOOD = "WharfTimberWrap"
STONE = "CanalMasonryWrap"


def _tray(m, x, y, z, cane, cord, filled):
    # Two cleats on the rails carry a woven insert. A short grip stands
    # proud of the near edge so a worker can slide the frame out to turn it.
    for end in (-1, 1):
        m.box(WOOD, (x+end*35, y, z+1.9), (3, 42, 3.8), .45)
        m.box(WOOD, (x, y+end*19.5, z+1.9), (67, 3, 3.8), .4)
    for i in range(12):
        m.box(cane, (x, y-16.5+3*i, z+.8), (67, 2.8, 1.6), .24)
    for x0 in (x-8, x+8):
        m.box(WOOD, (x0, y-23, z+2), (2.4, 5, 2.6), .35)
    m.box(WOOD, (x, y-26, z+2), (19, 2.6, 2.8), .5)
    if not filled:
        return
    # The front bundle has been untied and spread to catch the sea air.
    for i in range(10):
        v = y-15+1.7*i
        m.tube(cane, [(x-28+i%4, v, z+2.3), (x+27-i%3, v, z+2.3)], .72, 6)
    for j, count in enumerate((5, 4, 3)):
        for i in range(count):
            v, h = y+6+1.6*i+j*.8, z+2.4+j*1.38
            m.tube(cane, [(x-26-j%2, v, h), (x+26+i%2, v, h)], .8, 6)
    for dx in (-17, 17):
        path = [(x+dx, y+v, z+h) for v, h in
                ((5, 1.5), (13.4, 1.5), (13.4, 3), (11, 6.4),
                 (7.4, 6.4), (5, 3), (5, 1.5))]
        m.tube(cord, path, .5, 6)


def drying_steps(m, course, cell):
    """Fit the SCN_D6_16 work surface back to the curved lookout kerb."""
    # The north and south shoulders differ by 27 cm. The long stone
    # stays inside the 81 cm pitch. Two returns close the trench at the
    # shop end without raising the kerb through the public lane.
    course(m, -174, 174, -81, 1, 0, 1, depth=68)
    course(m, -174, 174, -185, -81, -10, 2, depth=58)
    course(m, -242, -174, -164, -62, -17, 3, depth=56)
    course(m, -286, -242, -161, -65, -25, 2, depth=50)
    # Turn across the bare pocket at the bend, just under the arcade
    # plinth. This keeps the inside line clear of the first column drum.
    course(m, 174, 407, -310, -78, -15, 4, along_x=False, depth=58)

    # A separate raised return behind the counter keeps the split canes
    # above the damp slope. The frame is open to the wind on both sides.
    m.box(STONE, (-10, 33, -34), (204, 64, 68), 1.2)
    m.block((-10, 33, 38), (204, 64, 212))
    cane = cell("ContactClamp", 2, 0)
    cord = cell("ContactClamp", 3, 1)
    for x in (-97, -10, 77):
        m.box("StoneWrap", (x, 40, 7), (19, 24, 14), 1.1)
        m.box(WOOD, (x, 40, 78), (9, 10, 128), .8)
        m.box(WOOD, (x, 40, 142), (12, 14, 4), .65)
        for z in (81, 120):
            m.box(WOOD, (x, 28, z), (7, 62, 6), .55)
            m.beam(WOOD, (x, 38, z-27), (x, 8, z-2), 5)
    for z in (19, 81, 120, 136):
        m.box(WOOD, (-10, 48, z), (193, 7, 7), .6)
    for x in (-53.5, 33.5):
        m.beam(WOOD, (x-42, 49, 22), (x+42, 49, 79), 5)
    for z in (81, 120):
        for y in (6, 42):
            m.box(WOOD, (-10, y, z+5), (187, 5, 4), .45)
    _tray(m, -53.5, 22, 88, cane, cord, True)
    _tray(m, 33.5, 20.5, 88, cane, cord, False)
    _tray(m, 33.5, 23, 127, cane, cord, True)


def _hand_fan(m, cell):
    """A split-cane fan set down beside the tea. Handle points to the lane."""
    cane = cell("ContactClamp", 2, 0)
    binding = cell("ContactClamp", 3, 1)
    outline = [(243+13*math.cos(i*math.pi/12), 64+12*math.sin(i*math.pi/12))
               for i in range(24)]
    m.loft([[(x, y, z) for x, y in outline] for z in (84, 84.6)], cane)
    m.tube(binding, [(x, y, 84.4) for x, y in outline+[outline[0]]], .48, 6)
    for i in range(1, 13):
        x, y = outline[i]
        m.tube(cane, [(239, 54, 84.7), (x, y, 84.7)], .18, 5)
    m.tube(WOOD, [(234, 38, 84.9), (239, 54, 84.9), (243, 68, 84.9)],
           (1, .95, .26), 8)
    m.tube(binding, [(237.5, 49.2, 84.9), (239, 54, 84.9)], 1.08, 8)


def _rest_seat(m, cell):
    # A low, open-backed bench looks out over the hairpin. Support the
    # ends on stone shoes, with tenons visible through the front rail.
    peg = cell("ContactClamp", 2, 0)
    m.block((192, 62, 64), (186, 50, 40))
    m.block((192, 84, 104), (177, 9, 40))
    for x in (111, 273):
        m.box("StoneWrap", (x, 62, 47), (20, 54, 6), 1.1)
        for y in (44, 80):
            m.box(WOOD, (x, y, 64), (9, 9, 28), .8)
        m.box(WOOD, (x, 62, 56), (6, 39, 5), .4)
        m.box(WOOD, (x, 62, 74), (10, 50, 8), .6)
        m.tube(peg, [(x, 36.5, 74), (x, 39, 74)], 1.55, 8)
    for y in (43, 80):
        m.box(WOOD, (192, y, 74), (153, 6, 8), .55)
    m.box(WOOD, (192, 62, 56), (163, 6, 5), .6)
    for y in (45, 61, 77):
        m.box(WOOD, (192, y, 81), (186, 15.7, 6), .75)
    # Three framed, open lozenges keep the horizon visible between
    # the uprights. The crest dips in the middle then lifts at each end.
    for x in (111, 165, 219, 273):
        top = 124 if x in (111, 273) else 119
        m.beam(WOOD, (x, 81, 83), (x, 86, top), 6)
        m.tube(peg, [(x, 80, 94), (x, 83, 94)], 1.2, 8)
    for z, y in ((94, 82.5), (114, 85)):
        m.box(WOOD, (192, y, z), (163, 4, 4), .45)
    for x in (138, 192, 246):
        for sign in (-1, 1):
            p = (x+sign*23, 84, 104)
            m.beam(WOOD, (x, 82.5, 95), p, 3.1)
            m.beam(WOOD, (x, 85, 113), p, 3.1)
            m.beam(WOOD, p, (x+sign*25, 84, 104), 3.1)
    crest = [(192+94*i/16, 86, 118.5+7*(i/16)**2) for i in range(-16, 17)]
    m.tube(WOOD, crest, 3.6, 10)
    _hand_fan(m, cell)


def plum_landing(m, course, cell, rise):
    """Return each working flag and build the cross-steps from the low end."""
    # The upper flag continues under PlumTea_Stool, which has Street_D6
    # as its support and so is absent from the three ground-item outlines.
    if rise == 24:
        return 46, 212, -106, -33
    if rise == 12:
        return -62, 46, -84, 4
    if rise != 0:
        raise ValueError("Remeasure the three plum-tea courses")
    # Fill the hollow inside the bend. Stop below the existing cambered
    # flags where the two roads meet, and above the foot of the planters.
    course(m, -152, -62, -160, -84, 9, 1, depth=46)
    course(m, -152, 46, -375, -160, 15, 2, depth=52)
    course(m, -62, 46, -160, -84, 21, 3, depth=44)
    course(m, 46, 212, -184, -106, 24, 4, depth=48)
    # At the wheel-side corner the high plum-water cart sits 39 cm
    # above the soil. Return the front step around its outer cheek.
    course(m, 212, 300, -180, 18, 37, 5, depth=50, along_x=False)
    course(m, 300, 668, -166, -113.8, 46.5, 6, depth=52)
    course(m, 300, 342.25, -113.8, 53, 46.5, 7, depth=52, along_x=False)
    course(m, 46, 135, -33, -13, 24, 2, depth=54)
    course(m, 46, 135, -13, 18, 30, 3, depth=54)
    course(m, 135, 212, -33, 18, 33, 1, depth=48)
    # Turn the lower step around the uphill end of the rest seat.
    course(m, 34, 67, 18, 111, 28, 1, depth=48, along_x=False)
    course(m, 34, 178, 111, 158, 28, 2, depth=48)
    course(m, 67, 300, 18, 111, 44, 3, depth=56)
    _rest_seat(m, cell)
    return -136, -62, -84, 4
