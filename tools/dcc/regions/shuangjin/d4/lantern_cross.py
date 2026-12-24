"""Four paved approaches from the north lantern crossing to Ridge Lane.

All distances in centimetres in the sill frame. The first axis follows the
shop front. The second measures out into the street, opposite local Y.
"""

STONE = "CanalMasonryWrap"
SLATE = "StoneWrap"
TILE = "RoofTileWrap"

# Left, right, near, far, walking level above threshold. The automatic
# outdoor steps follow a single height sample and dive under the bank at
# these open shops. Keep the wide cross-stone at the door, then take the
# levels from both shoulders and the actual kerb.
APRONS = {
    # Sweet shop. The ridge rises again before the last three steps down.
    # The last stone spans the 14 cm change of level across the street.
    "BLD_D4_053": (
        (-132, 132, 43, 485, 9),
        (-132, 132, 485, 962, 17),
        (-132, 132, 962, 1207, 25),
        (-132, 132, 1207, 1493, 38),
        (-148, 148, 1493, 1530, 23),
        (-148, 148, 1530, 1567, 8),
        (-148, 148, 1567, 1604, -7),
    ),
    # Lantern maker. Turn left, clear of the diagonal post at (93,365).
    "BLD_D4_054": (
        (-154, 116, 43, 93, 9),
        (-178, 112, 93, 272, 16),
        (-178, 112, 272, 322, 11),
        (-196, 65, 322, 386, 5),
    ),
    # Noodle shop. Land on the high bank before descending to the lane.
    "BLD_D4_056": (
        (-133, 133, 43, 137, 1),
        (-133, 133, 137, 186, -15),
        (-133, 133, 186, 439, -31),
    ),
}


def _border(m, x, near, far, top):
    """Bed a line of fired tile with pairs of long, light stone lozenges."""
    count = max(1, round((far-near)/88))
    length = (far-near)/count
    for i in range(count):
        y = -near-length*(i+.5)
        m.box(STONE, (x, y, top-34), (16, length, 66))
        m.box(TILE, (x, y, top-4.8), (16, length-.26, 10), .54)
        for sign in (-1, 1):
            mid = y+sign*length*.245
            def ring(a, b, dz):
                return [(x-a, mid, top+dz), (x, mid-b, top+dz),
                        (x+a, mid, top+dz), (x, mid+b, top+dz)]
            m.loft((ring(5.7, length*.19, -3),
                    ring(5.7, length*.19, .38),
                    ring(5.1, length*.18, .84)), SLATE)
    m.block((x, -(far+near)/2, top-33), (16, far-near+.06, 67))


def landing(m, key, course):
    """Continue the cross-stone to the turned side of the road."""
    for i, (left, right, near, far, top) in enumerate(APRONS[key]):
        course(m, left, right, -far, -near, top, i+1, depth=74)
        if key == "BLD_D4_053" and near < 1493:
            for x in (left-8, right+8):
                _border(m, x, near, far, top)
        elif key == "BLD_D4_054" and near == 93:
            _border(m, left-8, near, far, top)
        elif key == "BLD_D4_056" and near == 186:
            for x in (left-8, right+8):
                _border(m, x, near, far, top)

    # At the sweet stall, two smaller flights turn with the crosswalk.
    # Their lowest stones lap different treads of the rising street.
    if key == "BLD_D4_053":
        course(m, -300, -148, -1493, -1271, 45, 7, along_x=False)
        course(m, -555, -300, -1360, -1313, 47, 8)
        course(m, -555, -300, -1493, -1360, 55, 9)
        for i in range(3):
            lip = -1493-37*i
            course(m, -300, -148, lip-37, lip, 33-i*14.5, i)
            course(m, -555, -300, lip-37, lip, 47-i*14.5, i+1)
    elif key == "BLD_D4_054":
        # A side entrance for carriers coming down the lower walk.
        for i, top in enumerate((1, -13, -27)):
            edge = -194-i*39
            course(m, edge-39, edge, -274, -110, top, i, along_x=False)
    elif key == "BLD_D4_056":
        # Return the steps down both sides. At the far end turn the last
        # step up again to catch the kerb at its two different stations.
        for sign in (-1, 1):
            end = 451 if sign < 0 else 420
            left, right = sorted((sign*149, sign*191))
            course(m, left, right, -end, -186, -37, 1, along_x=False)
            left, right = sorted((sign*191, sign*237))
            course(m, left, right, -290, -198, -42, 2, along_x=False)
            course(m, left, right, -367, -290, -48, 3, along_x=False)
            course(m, left, right, -end, -367, -38, 4, along_x=False)
            # A low capped return marks the end of the side entrance.
            # Sit the back of each stone across the skew kerb.
            back = 448 if sign < 0 else 399
            length, y = back-369, -(back+369)/2
            x = sign*253
            m.box(STONE, (x, y, -56), (32, length, 62), .8)
            m.box(SLATE, (x, y, -21), (34, length+2, 9), 1.1)
            m.block((x, y, -51.75), (34, length+2, 70.5))


def counter_header(m, course):
    """Square up to the fixed stone bed at the osmanthus stall, STL_D4_044.

    Laid on the pitch axis, two degrees off the walk. Turn back under
    the last flags of the landing without covering the table feet.
    """
    course(m, 11939, 12217, -11901.7, -11837, 871, 8, depth=49)


def ridge_header(m, course):
    """Bridge the slot behind the second sill return at 040.

    The 176 cm recess in the road continues beyond the end of the top
    flag. Carry one transverse course under the skew kerb. Include the
    two small shoulders behind the independently capped wing walls.
    """
    course(m, -156, 156, -229, -188, 19, 5, depth=101)
    for i, (left, right) in enumerate(((-205, -156), (156, 255))):
        course(m, left, right, -229, -166, 19, i, depth=101)
