"""Stone yards and landings at the north lantern crossing. Dimensions in cm."""

MASONRY = "CanalMasonryWrap"
FLAG = "StoneWrap"

# The doors swing inwards. Back the board joints under the whole sweep
# of the shared party house and under the tea room entry. The new kits
# have a continuous rebate. Keep all stone just below the moving leaf.
def threshold(m, owner):
    depth = 152 if owner in ("BLD_D4_069", "BLD_D4_070") else 24
    m.box(MASONRY, (0, (depth-94)/2, -22.55), (318, depth+94, 44), solid=True)
    for side in (-1, 1):
        if owner == "BLD_D4_068" and side == 1:
            # The return stone runs across this end of the threshold.
            continue
        m.box(FLAG, (side*149, -66, -15), (20, 43, 35), .94)


def _work_yard(m, course):
    # From the shuttered lantern court to the stacked writer's house.
    # Carry the landing round the corner to the smaller rib workshop.
    course(m, 9254, 9601, -13132, -13055, 665, 0)
    course(m, 9126, 9714, -13055, -12665, 669, 1)
    course(m, 9714, 9966, -13055, -12665, 679, 2)
    course(m, 9670, 9842, -13100, -13055, 668, 3)
    course(m, 9966, 10058, -12900, -12665, 692, 3, along_x=False)
    course(m, 9966, 10058, -12665, -12176, 682, 4, along_x=False)
    # Each long riser is shared by both approaches. Last tread runs
    # through to the writing-house landing at the foot of the stairs.
    for i, (a, b, z) in enumerate((
            (10058, 10127, 694), (10127, 10196, 705),
            (10196, 10270, 717), (10270, 10348, 730))):
        course(m, a, b, -12900, -12176, z, i, along_x=False, depth=83)
    # Return the foot of each step across the high shoulder of the bank.
    # Both axes must climb together. There is a 47 cm rise over the last
    # metre south of the writing-house foundation.
    for i, (a, b, north, south, z) in enumerate((
            (9966, 10020.5, -13020, -12900, 692.5),
            (10020.5, 10050, -13020, -12931, 707.75),
            (10050, 10078, -13020, -12962, 723),
            (10078, 10348, -13020, -12962, 739),
            (10050, 10127, -12962, -12931, 723),
            (10127, 10196, -12962, -12931, 730),
            (10196, 10348, -12962, -12931, 739),
            (10020.5, 10058, -12931, -12900, 707.5),
            (10058, 10127, -12931, -12900, 709),
            (10127, 10196, -12931, -12900, 718),
            (10196, 10270, -12931, -12900, 730),
            (10270, 10348, -12931, -12900, 740))):
        course(m, a, b, north, south, z, i)
    course(m, 10348, 10656, -13020, -12640, 744.5, 5)
    course(m, 10348, 10646, -12640, -12176, 741, 6)
    course(m, 10309, 10600, -12176, -11828, 744, 7)
    # Stop short of the low stone on the northwest leg of CONN_D4_110.
    course(m, 10285, 10532, -11828, -11578, 734, 8)
    # Return the last two flags to the lower street beside the canopy.
    course(m, 10058, 10183, -12176, -12135, 691, 1)
    course(m, 10532, 10600, -11828, -11784, 733, 3)
    course(m, 10267, 10309, -12176, -11828, 729, 2, along_x=False)
    course(m, 10225, 10267, -12176, -11828, 714, 3, along_x=False)
    course(m, 10183, 10225, -12176, -11828, 701, 4, along_x=False)
    course(m, 10242, 10285, -11828, -11624, 719, 5, along_x=False)
    course(m, 10199, 10242, -11828, -11668, 706, 6, along_x=False)


def _bakers_walk(m, course):
    # There is over a metre of relief across the kitchen plot.
    # Climb over the brow, then step down beneath the rising road.
    course(m, 12412, 12660, -13122, -12678, 909, 3, depth=102)
    course(m, 12412, 12648, -12678, -11689, 920.5, 4, depth=102)
    for i, (a, b, z) in enumerate((
            (-11689, -11651, 909), (-11651, -11613, 898),
            (-11613, -11577, 888.5))):
        course(m, 12412, 12648, a, b, z, i)
    # Fold the stair around both exposed sides. Leave a path past the
    # canopied pitch instead of ending the walk with a half-metre drop.
        course(m, 12370, 12412, a, b, z-14, i+1)
        course(m, 12328, 12370, a, b, z-23.5, i+2)
    for i, z in enumerate((882.5, 872, 861.5, 854.5)):
        start = -11689+28*i
        course(m, 12286, 12328, start, start+28, z, i+3)
    for i, z in enumerate((906, 892, 878, 865)):
        edge = 12412-42*i
        end = (-11689, -11689, -11868, -12056)[i]
        course(m, edge-42, edge, -12336, end, z, i, along_x=False)
    # Carry the level stone return under the serving window. Visitors
    # stand one step down from the long north course, beside the gate.
    course(m, 12248, 12320, -13157, -13076, 895.75, 4)
    course(m, 12320, 12366, -13157, -13067, 895.75, 6, along_x=False)
    course(m, 12366, 12412, -13157, -13100, 896, 5, along_x=False)
    for i, z in enumerate((896, 881, 866, 852)):
        edge = 12412-46*i
        start = (-13100, -13067, -13041, -13018)[i]
        course(m, edge-46, edge, start, -12720, z, i, along_x=False)
    # Make a direct delivery turn behind the almond seller. Lap the
    # lozenge border on the 053 path, well short of the serving pitch.
    for i, (a, b, z) in enumerate((
            (11766, 11965, 849), (11965, 12140, 851),
            (12140, 12228, 861), (12228, 12274, 871),
            (12274, 12320, 881), (12320, 12366, 894),
            (12366, 12412, 908))):
        course(m, a, b, -12678, -12336, z, i, along_x=False, depth=94)
    course(m, 12140, 12228, -12720, -12678, 848, 1)
    course(m, 12140, 12244, -12336, -12294, 855, 2)
    for i, z in enumerate((863, 876, 890, 903)):
        edge = 12228+46*i
        course(m, edge, edge+46, -12720, -12678, z, i)


def _south_steps(m, course):
    # Keep the tea tray route east of the fan-string support at 9730.
    course(m, 9765, 10093, -10961, -10655, 698, 6)
    course(m, 9790, 10104, -11128, -10961, 697, 7)
    course(m, 9790, 10104, -11167, -11128, 710, 8)
    course(m, 9790, 10104, -11224, -11167, 720.5, 9)
    course(m, 9722, 9765, -10961, -10747, 683, 8, along_x=False)
    course(m, 9753, 9790, -11128, -10961, 683, 9, along_x=False)
    course(m, 9753, 9790, -11161, -11128, 696, 10)
    course(m, 9753, 9790, -11198, -11161, 710, 11)
    # The calligrapher's double doors face across the grade. The short
    # flight fits between the work terrace and the higher eastern kerb.
    course(m, 11328, 11600, -10856, -10562, 865, 4)
    course(m, 11283, 11564, -11124, -10856, 858.5, 5)
    for i in range(4):
        edge = -11124-30*i
        course(m, 11283, 11564, edge-30, edge, 849-15*i, i)
        # Lower courses turn through a right angle to meet the hillside.
        for j, z in enumerate(((834, 819, 804), (820, 806, 792),
                               (806, 793, 780), (792, 779))[i]):
            end = 11283-41*j
            course(m, end-41, end, edge-30, edge, z, i+j+1)
    for i in range(3):
        end = 11328-45*i
        south = (-10562, -10572, -10628)[i]
        course(m, end-45, end, -10856, south, 850.5-13*i, i, along_x=False)
        end = 11283-41*i
        course(m, end-41, end, -11124, -10856, 844-14.5*i, i+1, along_x=False)


def _cheek(m, x, start, finish):
    """Stone elbows and a raked cap at the steep, uphill ends.

    The bank is too high for a turn here. Keep the open stair on the
    downhill side, with the high parapet facing the climbing street.
    """
    y0, z0 = start
    y1, z1 = finish
    for y, z in (start, finish):
        m.box(MASONRY, (x, y, z-47), (40, 34, 113), 1.85)
        m.box(FLAG, (x, y, z+10), (44, 38, 8), 1.35)
        m.box(MASONRY, (x, y, z+17), (32, 28, 9), 1.4)
        m.block((x, y, z-41), (40, 36, 125))
        for side in (-1, 1):
            def petal(r, lift):
                return [(x+side*(19+lift), y+side*a*r, z-13+b*r)
                        for a, b in ((0, -1), (.86, 0), (0, 1), (-.86, 0))]
            m.loft([petal(10, 0), petal(10, 1.9), petal(7, 3)], FLAG)
    def ring(inset, dz):
        return [(x+offset, y, z+dz) for offset, y, z in (
            (-inset, y0, z0), (inset, y0, z0), (inset, y1, z1), (-inset, y1, z1))]
    m.loft([ring(18.5, -103), ring(18.5, -4)], MASONRY)
    m.loft([ring(19.35, -6), ring(19.35, 2), ring(18, 4)], FLAG)
    m.beam(FLAG, (x, y0, z0-5), (x, y1, z1-5), (36, 14), solid=True)
    m.block((x, (y0+y1)/2, min(z0, z1)-39), (37, y1-y0, 86))


def rails(m):
    _cheek(m, 12666, (-11680, 958), (-11598, 929))
    _cheek(m, 11582, (-11204, 854), (-11125, 895))


def pave(m, course):
    _work_yard(m, course)
    _bakers_walk(m, course)
    _south_steps(m, course)
