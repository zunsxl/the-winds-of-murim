"""Joinery for the east guild walk. All dimensions are in local centimetres."""

from __future__ import annotations

import math


WOOD = "TimberWrap"
DRY = "TimberWrapDry"
STONE = "StoneWrap"
TILE = "RoofTileWrap"


def drip_tile(m, x, y, z):
    """Press a flared face directly into the lower edge of the canopy."""
    rim = [(x+7*math.cos(i*math.pi/4), y-2, z+7*math.sin(i*math.pi/4)) for i in range(8)]
    # The tile bed closes the back of each boss. Only the pressed face
    # and the short collar below the end of the barrel are exposed.
    back = [(a, y+2, b) for a, _, b in rim]
    faces = [(i, (i+1)%8, 16) for i in range(8)]
    faces.extend((i, i+8, (i+1)%8+8, (i+1)%8) for i in range(8))
    m.solid(TILE, rim + back + [(x, y-7, z)], faces)


def stair_trim(m, run, rise):
    """Land the inclined handrail on a pegged newel and a separate stone shoe."""
    # In the stair frame +X climbs the flight. The centre of the handrail
    # lies 107 cm to the right, safely outside the two-metre clear run.
    y = -107
    m.box(STONE, 0, y, 0, 19, 13, 8)
    m.box(STONE, 0, y, 7, 15, 11, 8)
    m.box(WOOD, 0, y, 14, 11, 10, 88)
    m.box(WOOD, 0, y, 83, 13, 11, 6)
    m.box(WOOD, 0, y, 99, 14, 12, 6)
    m.turned(WOOD, 0, y, 105, [(5.4, 0), (6, 4), (4.6, 7), (4, 9), (1.6, 11)], 8)
    # A dark scribed top rail and the projecting tails of housed treads
    # read from below as well as from the head of the stairs.
    m.beam(WOOD, (0, y, 100), (run, y, rise+100), 8.6, 5)
    for i in range(20):
        x, z = (i+.5)*run/20, (i+1)*rise/20
        m.box(WOOD, x, -102.4, z-12, 8, 2.4, 6)
        if i % 3 == 1:
            m.turned(WOOD, x, -103.5, z-9, [(1.8, 0), (1.45, 1)], 8, True)
        if i % 4 == 0:
            m.box(WOOD, i*run/20, y, i*rise/20+66, 7, 7, 4)


def _warehouse(m, half):
    """Deep, lapped loading braces and ironwood bars in the high stock bay."""
    # Set back behind the outer columns at y=-32. Leave the slide pocket
    # and the recessed serving counter clear.
    for hand in (-1, 1):
        outside = hand*(half-29)
        inside = hand*219
        for x, sign in ((inside, hand), (outside, -hand)):
            m.beam(WOOD, (x, -18, 207), (x+86*sign, -18, 321), 15, 14)
            m.beam(WOOD, (x, -18, 263), (x+130*sign, -18, 321), 12, 12)
            m.box("tenon", x+sign*9, -26, 214, 8, 3, 17)
        m.box(WOOD, (outside+inside)/2, -18, 306, abs(outside-inside), 17, 18)
    # A high tally window behind the counter looks onto the cart apron.
    x = (half+176)/2
    for i in range(-4, 5):
        m.box(WOOD, x+23*i, 83, 102, 5, 6, 155)
        m.box(WOOD, x+23*i, 79, 179, 8, 4, 6)
    m.box(WOOD, x, 82, 178, half-192, 7, 8)
    m.box(WOOD, x, 92, 254, half-192, 24, 9)


def _weighing_room(m, half):
    """Two unequal propped leaves beside the scale, with a grooved headboard."""
    center = (half+176)/2
    wide = half-206
    m.box(WOOD, center, 37, 248, wide+17, 16, 12)
    m.box(WOOD, center, 54, 129, wide+23, 22, 16)
    for i, (left, width, angle) in enumerate(((-.5, .54, .39), (.04, .46, .23))):
        x = center + (left+width/2)*wide
        width = wide*width-3
        # Hinges are set into the top. The outboard edge is seen over
        # the service shelf, well inside the column line.
        y0, z0 = 34, 249
        def leaf(u, t):
            return x+u, y0-t*math.cos(angle), z0-t*math.sin(angle)
        for j in range(6):
            t = (j+.5)*9
            m.beam(DRY, leaf(-width/2, t), leaf(width/2, t), 9.25, 4)
        for side in (-1, 1):
            u = side*(width/2-12)
            m.beam(WOOD, leaf(u, 0), leaf(u, 55), 7, 7)
            m.beam(WOOD, (x+u, 45, 133+8*i), leaf(u, 51), 4, 5)
            m.box("tenon", x+u, 36, 245, 9, 6, 12)
        m.beam(WOOD, leaf(-width/2, 55), leaf(width/2, 55), 5, 8)
    for j in range(4):
        m.box(WOOD, -center, 15+j*2, 233+j*9, wide, 6, 4)


def _household(m, half):
    """Privacy lattice at the edge of the family gallery, above the sightline."""
    for hand in (-1, 1):
        center = hand*((half+119)/2-12)
        span = half-172
        for z in (112, 118, 259, 265):
            m.box(WOOD, center, -29, 360+z, span+33, 6, 4)
        unit = span/4
        for i in range(5):
            x = center+(i-2)*unit
            m.box(WOOD, x, -29, 360+108, 5, 6, 162)
            if i==4:
                continue
            # A stepped loop and pierced diamond fitted within each light.
            for h in (-1, 1):
                m.box(WOOD, x+unit*(.5+.31*h), -29, 489, 3, 4, 44)
                m.box(WOOD, x+unit*(.5+.31*h), -29, 566, 3, 4, 44)
                for v in (-1, 1):
                    m.beam(WOOD, (x+unit*.5, -29, 550+v*27),
                           (x+unit*(.5+h*.41), -29, 550), 4, 3)
            for z in (490, 608):
                m.box(WOOD, x+unit*.5, -29, z, unit*.69, 4, 3)


def front(m, half, depth, fittings):
    _, sign, lantern = fittings
    with m.at(0, -depth):
        # Key both timber drops into the porch header. A short projecting
        # arm seats the loop outside the braces and well clear of the track.
        for u, v, height in (sign, lantern):
            m.box(WOOD, u, -33, height+4, 10, 15, 325-height)
            m.box(WOOD, u, (v-28)/2, height, 16, -v-18, 7)
            m.box("tenon", u, v-4, height+2, 7, 2, 4)
        {
            "SM_Kit_D3_11": _warehouse,
            "SM_Kit_D3_12": _weighing_room,
            "SM_Kit_D3_13": _household,
        }[m.stem](m, half)
