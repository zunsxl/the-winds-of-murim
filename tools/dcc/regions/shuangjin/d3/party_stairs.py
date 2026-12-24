"""Stone beds and housed timber flights shared by the two D3 party houses."""

STONE = "StoneWrap"
WOOD = "TimberWrap"
DRY = "TimberWrapDry"


def point_joints(m, half, depth, stones):
    """Pack the open head joints, keeping a shadow on each face of the wall."""
    # The course runs from 22.5 to 44 cm, with a 16 mm open joint.
    # Bury the ends of each key 3 mm into its beds and shoulders.
    pitch = 2*half/stones
    for i in range(1, stones):
        m.box(STONE, i*pitch-half, 10-depth, 22.2, 2.2, 16.4, 22.1)


def stair(m, run, rise):
    """The handrail on this return faces +Y. The pitch rises along +X."""
    y = 107
    pitch = rise/run
    tread = run/20
    # The foot ends within the existing return. The smallest inside
    # coordinate on the shoe is 100.5, clear of the full 2 m walk.
    m.box(STONE, 0, y, 0, 17, 13, 8.5)
    m.box(STONE, 0, y, 8, 14, 11, 7.5)
    m.box(DRY, 0, y, 15, 11, 10, 89)
    m.box(WOOD, 0, y, 19, 12, 11.5, 5)
    m.box(WOOD, 0, y, 86, 13, 11, 4)
    m.box(DRY, 0, y, 101, 15, 12, 6)
    m.turned(DRY, 0, y, 106, [(5.4, 0), (6, 3), (5.6, 5), (4, 7),
                              (4.8, 10), (3, 13), (1.6, 14)], 10)
    # Raised grip, lower rail and pegged flame-shaped ornaments. Leave
    # the last bay plain where the stair meets the upper return screen.
    for h, width, thick in ((101.5, 9.6, 4.2), (60, 5.8, 4.5)):
        # Keep the visual bounds local to each tread. A single sloping
        # member spans the full run and both storeys in a door sweep.
        for i in range(20):
            a = max(2, i*tread)
            b = min(run-4, (i+1)*tread)
            m.beam(WOOD, (a, y, h+a*pitch), (b, y, h+b*pitch), width, thick)
    for i in range(1, 19):
        x = i*tread
        z = x*pitch
        if i % 3 == 1:
            m.box(DRY, x, y, z+14, 7.8, 8.2, 65)
            m.box(WOOD, x, y, z+18, 10, 9.2, 5)
            m.box(WOOD, x, y, z+70, 10, 9.2, 5)
        # In each opening two slim shoulders follow the inclined rail.
        # Both shoulders end inside the balusters or the new crosspiece.
        x0, x1 = x+2, x+tread-2
        xm = x+tread/2
        point = (xm, y, xm*pitch+29)
        for end in (x0, x1):
            m.beam(DRY, point, (end, y, end*pitch+53), 3.8, 3.2)
        m.beam(DRY, point, (xm, y, xm*pitch+60), 3.2, 3.2)
        if i % 2:
            m.turned(WOOD, xm, y+2.8, xm*pitch+35, [(2.6, 0), (2.2, 1.7)], 8, True)

    # Lock the lower treads together below their short grain. End the
    # bearers at a crosspiece before the high bay over the workbench.
    for dy in (-52, 52):
        m.beam(DRY, (19, dy, 19*pitch-15), (10*tread, dy, rise/2-15), 11, 18)
    for i in (1, 4, 7):
        x = (i+.5)*tread
        m.box(DRY, x, 0, i*rise/20-9, 10, 185, 10)
    mid = run/2
    m.box(DRY, mid+1, 0, rise/2-29, 13.8, 185, 23)
    for dy in (-52, 52):
        m.box(WOOD, mid+1, dy, rise/2-31, 16, 13, 4)
        m.box(DRY, mid+1, dy, rise/2-34, 8.5, 6.5, 5)
