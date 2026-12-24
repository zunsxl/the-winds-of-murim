"""Surveyed stall and workstation heights for Shuangjin, in world centimetres.

These are authoring inputs to both the scene compiler and street mesh builder.
Use the higher of the H16 diagonals, visible paving and blocking surface at
the fitted pitch. Avoid shimming a level course. Where a foot crosses a grade
change, carry the work on a cut stone bed inside its existing reservation.

A single height carries the whole pitch. Split beds follow the ground items
in recipe order. Children inherit their parent, never the neighbouring bed.
Stock has a separately reserved position. Recheck supports against exported
geometry after changing a pitch, grade or recipe.
"""


# Fit the dressed ribbons around existing party walls. Keep the layout's
# feeder graph and original widths. Terrain and FBX share these stations.
WEST_RIBBONS = {
    'LNK_D1_CentralFreightAlley': ((-13820, 350, 197), (-12300, 300, 210), (-10100, 350, 226)),
    'LNK_D1_BlackMarketEastLane': ((-12700, 8800, 203), (-10200, 9100, 219),
                                    (-9600, 11800, 227), (-10200, 13300, 230), (-12700, 13250, 210)),
    'LNK_D3_GuildEastCross': ((5400, -25100, 645), (5400, -21000, 648),
                              (4600, -18500, 646), (4600, -16850, 645)),
    'LNK_D3_EastGuildQuarterLane': ((8600, -20180, 698), (10000, -20180, 715),
                                    (11600, -20600, 734), (13800, -20600, 766)),
    'LNK_D3_NorthGuildRimWalk': ((11900, -25100, 733), (11900, -24200, 734),
                                (11800, -20600, 737), (11800, -16900, 733)),
}


def warehouse_approach(x_cm):
    """Feather the freight lane down to the reseated 085 entrance."""
    return 362 + .065 * max(0, abs(x_cm-2450)-200)


# Turn the east cross-stairs past the occupied side of each ridge house.
# The cliff path rounds the south corner of 019 before meeting the terrace.
EAST_RIBBONS = {
    'LNK_D4_MidTeahouseAlley': ((8100,1450,730),(10700,1450,891),(12200,890,987),
                                (13050,890,1039),(13500,1450,1049)),
    'LNK_D4_MartialNorthAlley': ((8100,5600,761),(10700,5600,902),(11800,5050,1010),
                                (12900,5050,1051),(13550,5600,1065)),
    'LNK_D4_SouthLanternCross': ((8150,13400,807),(10700,13400,939),(12300,13100,1062),
                                (13200,13100,1108),(13550,13400,1120)),
    'LNK_D6_ShrineEastCross': ((11800,20850,2564),(11800,23200,2600),(12400,25400,2604)),
    'LNK_D6_WestSeaCliffLookout': ((-13200,19800,2333),(-15400,21800,1866),(-15200,24600,1838),
                                   (-12600,25600,1635),(-9350,25350,2250),(-8100,25300,2400),
                                   (-7510,24850,2400),(-7400,24400,2400)),
}

# Open flagstones between ScholarCourtClimb and the south terrace houses.
SCHOLAR_WELL = (18525, 1710, 1948)


# Set directly onto an existing level surface.
DIRECT = {
    'SCN_D1_03': 192, 'SCN_D1_20': 192, 'SCN_D1_22': 203, 'STL_D1_017': 210, 'STL_D1_027': 203,
    'STL_D1_035_Stock': 210,
    'STL_D2_035': 360, 'STL_D2_050_Stock': 471, 'STL_D2_063': 285,
    'STL_D2_063_Stock': 285, 'STL_D2_064_Stock': 265, 'STL_D2_066': 284,
    'STL_D2_067_Stock': 286, 'STL_D2_068_Stock': 287,
    'STL_D2_076_Stock': 417, 'STL_D2_080_Stock': 437,
    'SCN_D3_10': 571, 'STL_D3_014': 606,
    'SCN_D4_10': 712, 'STL_D4_007_Stock': 718, 'STL_D4_012': 768, 'STL_D4_013': 724,
    'STL_D4_033_Stock': 799, 'STL_D4_036': 793, 'STL_D4_039_Stock': 793,
    'SCN_D5_18': 1760, 'SCN_D5_36': 1992, 'STL_D5_002': 1922, 'STL_D5_004': 1940,
    'STL_D5_006': 1939, 'STL_D5_008': 1953, 'STL_D5_010': 1948, 'STL_D5_012': 1960,
    'STL_D5_014': 1961,
    'STL_D4_029_Stock': 765, 'STL_D4_035_Stock': 714, 'STL_D4_045_Stock': 769,
    'STL_D4_051_Stock': 818,
}


# D1 stone already cut and laid before the shipyard and tally stalls changed
# stock. Keep those foundations independent of the dimensions of the goods.
# Survey datum X, Y, heading, then the four local edges (left, right, front,
# back) from the 8939e058b courses. Heights still come from COURSES below.
D1_LAID_BEDS = {
    'STL_D1_037':       (-14232, -26100, 12, (-162.386030, 162.113970, -128.875315, -3.875315)),
    'STL_D1_037_Stock': (-14232, -26100, 12, ( -46.778949,  46.221051,    7.975257, 74.975257)),
    'STL_D1_038':       (-11575, -26110,  1, (-149.435731, 148.504177, -168.706205, -3.706205)),
    'STL_D1_038_Stock': (-11575, -26110,  1, ( -55.214489,  54.785511,    7.510599, 81.510599)),
    'STL_D1_041_Stock': (-13173,    -32,179, ( -54.785511,  55.214489,    7.510599, 81.510599)),
    'STL_D1_042':       (-11287,    636,  1, (-166.384423, 166.701057, -128.534272, -3.534272)),
    'STL_D1_043':       (-10082,   2513,259, (-117.994616, 118.468529, -102.416145, -4.416145)),
    'SCN_D1_30':        (-13484,    603,359, (-177.714427, 177.441453,  -89.879882, -3.517778)),
    'SCN_D1_31':        (-10720,     67,181, (-165.712733, 165.068315,  -84.645681, -3.401101)),
}


# Top of the dressed stone. Adjacent items of equal height share one bed.
COURSES = {
    # D3 infill bearing courses above the finished aprons and H16.
    'STL_D3_027': 560, 'STL_D3_028': 548, 'STL_D3_029': 627,
    'STL_D3_030': 633, 'STL_D3_031': 654, 'STL_D3_032': 743,
    'SCN_D3_29': 548, 'SCN_D3_30': 561, 'SCN_D3_31': 547, 'SCN_D3_32': 382,
    'SCN_D3_33': 628, 'SCN_D3_34': 659, 'SCN_D3_35': 728, 'SCN_D3_36': 836,
    # SJ0214 west work surfaces above the higher H16 diagonal, paving and UBX.
    'SCN_D1_15': 194, 'SCN_D1_16': 205, 'SCN_D1_17': 217, 'SCN_D1_18': 232, 'SCN_D1_25': 198,
    'SCN_D1_26': 227, 'SCN_D1_27': 200, 'SCN_D1_29': 225, 'SCN_D1_30': 199, 'SCN_D1_31': 221,
    'SCN_D1_33': 211, 'SCN_D1_34': 221, 'SCN_D1_35': 223, 'SCN_D1_36': 210, 'SCN_D2_28': 364,
    'SCN_D2_30': 409, 'SCN_D2_39': 453, 'SCN_D2_45': 283, 'SCN_D2_46': 267, 'SCN_D2_48': 434,
    'SCN_D2_50': 346, 'SCN_D2_51': 339, 'SCN_D2_52': 438, 'SCN_D2_53': 301, 'SCN_D2_54': 404,
    'SCN_D2_55': 467, 'SCN_D2_56': 370, 'SCN_D2_57': 281, 'SCN_D2_59': 340, 'SCN_D2_60': 455,
    'SCN_D2_62': 278, 'SCN_D2_63': 472, 'SCN_D3_02': 489, 'SCN_D3_06': 498, 'SCN_D3_16': 550,
    'SCN_D3_17': 469, 'SCN_D3_18': 608, 'SCN_D3_19': 613, 'SCN_D3_20': 593, 'SCN_D3_21': 635,
    'SCN_D3_23': 649, 'SCN_D3_24': 701, 'SCN_D3_25': 750, 'SCN_D3_27': 736, 'SCN_D3_28': 749,
    'STL_D1_002': 215, 'STL_D1_003': 204, 'STL_D1_005': 211, 'STL_D1_005_Stock': 210, 'STL_D1_006': 201,
    'STL_D1_008': 215, 'STL_D1_011': 208, 'STL_D1_012': 201, 'STL_D1_015': 192, 'STL_D1_020': 217,
    'STL_D1_020_Stock': 220, 'STL_D1_023': 211, 'STL_D1_026_Stock': 220, 'STL_D1_034_Stock': 197,
    'STL_D1_037': 201, 'STL_D1_037_Stock': 200, 'STL_D1_038': 216, 'STL_D1_038_Stock': 214,
    'STL_D1_039': 202, 'STL_D1_041': 207, 'STL_D1_041_Stock': 205, 'STL_D1_042': 220, 'STL_D1_043': 229,
    'STL_D1_044': 212, 'STL_D1_045': 219, 'STL_D1_046': 215, 'STL_D2_034_Stock': 433, 'STL_D2_044_Stock': 411,
    'STL_D2_093_Stock': 354, 'STL_D2_101': 283, 'STL_D2_103': 427, 'STL_D2_103_Stock': 428,
    'STL_D2_104': 424, 'STL_D2_104_Stock': 420, 'STL_D2_105': 417, 'STL_D2_105_Stock': 412,
    'STL_D2_106': 446, 'STL_D2_107': 375, 'STL_D2_108': 354, 'STL_D2_108_Stock': 343, 'STL_D2_109': 419,
    'STL_D2_110': 313, 'STL_D2_110_Stock': 311, 'STL_D2_111': 394, 'STL_D2_112': 473, 'STL_D2_112_Stock': 455,
    'STL_D3_008': 608, 'STL_D3_010': 608, 'STL_D3_012': 608, 'STL_D3_012_Stock': 604, 'STL_D3_016_Stock': 606,
    'STL_D3_017': 541, 'STL_D3_018': 555, 'STL_D3_019': 481, 'STL_D3_022': 653, 'STL_D3_022_Stock': 653,
    'STL_D3_023': 649, 'STL_D3_023_Stock': 648, 'STL_D3_024': 719, 'STL_D3_024_Stock': 717,
    'STL_D3_025': 744, 'STL_D3_025_Stock': 743,
    'SCN_D1_04': 198, 'SCN_D1_06': 224, 'SCN_D1_07': 230, 'SCN_D1_08': 225, 'SCN_D1_09': 222,
    'SCN_D1_10': 229, 'SCN_D1_12': 227,
    'SCN_D1_19': 193, 'SCN_D1_21': 194,
    'STL_D1_001': 196,
    'STL_D1_004': 197,
    'STL_D1_009': 198,
    'STL_D1_013': 197, 'STL_D1_014': 218, 'STL_D1_016_Stock': 197, 'STL_D1_018': 197,
    'STL_D1_019_Stock': 197, 'STL_D1_021': 202, 'STL_D1_022': 197, 'STL_D1_024': 204,
    'STL_D1_025': 196, 'STL_D1_025_Stock': 196, 'STL_D1_026': 216,
    'STL_D1_028': 204, 'STL_D1_031': 198, 'STL_D1_033': 201, 'STL_D1_036': 201,
    'SCN_D2_01': 280, 'SCN_D2_02': 284, 'SCN_D2_03': 280, 'SCN_D2_05': 288, 'SCN_D2_06': 266,
    'SCN_D2_07': 264, 'SCN_D2_08': 264, 'SCN_D2_10': 295, 'SCN_D2_11': 308, 'SCN_D2_12': 310,
    'SCN_D2_13': 347, 'SCN_D2_14': 376, 'SCN_D2_15': 355, 'SCN_D2_16': (366, 354, 354, 354),
    'SCN_D2_17': (472, 472, 472, 465), 'SCN_D2_18': (481, 481, 481, 481, 493), 'SCN_D2_19': 263,
    'SCN_D2_20': 322, 'SCN_D2_21': 287, 'SCN_D2_22': 312, 'SCN_D2_23': 315, 'SCN_D2_24': 334,
    'SCN_D2_27': (396, 410, 410), 'SCN_D2_29': 439,
    'SCN_D2_31': 426, 'STL_D2_002': 394, 'STL_D2_003': 354, 'STL_D2_004': 287, 'STL_D2_006': 379,
    'STL_D2_006_Stock': 382, 'STL_D2_008': 372, 'STL_D2_010': 412, 'STL_D2_010_Stock': 397,
    'STL_D2_012': 430, 'STL_D2_014': 369, 'STL_D2_016': 426, 'STL_D2_018': 459,
    'STL_D2_018_Stock': 461, 'STL_D2_020': 434, 'STL_D2_022': 355, 'STL_D2_022_Stock': 349,
    'STL_D2_023': 354, 'STL_D2_024': 450, 'STL_D2_024_Stock': 444, 'STL_D2_026': 485,
    'STL_D2_026_Stock': 480, 'STL_D2_027_Stock': 359, 'STL_D2_028': 439, 'STL_D2_030': 407,
    'STL_D2_030_Stock': 388, 'STL_D2_032': 466, 'STL_D2_032_Stock': 465, 'STL_D2_034': 434,
    'STL_D2_036': 348, 'STL_D2_036_Stock': 348, 'STL_D2_038': 342, 'STL_D2_039': 366,
    'STL_D2_040': 475, 'STL_D2_042': (283, 269), 'STL_D2_042_Stock': 283, 'STL_D2_043': 301,
    'STL_D2_043_Stock': 295, 'STL_D2_044': (413, 422, 439), 'STL_D2_046': (383, 371),
    'STL_D2_046_Stock': 380, 'STL_D2_047': 436, 'STL_D2_048': 436, 'STL_D2_048_Stock': 425,
    'STL_D2_050': (477, 468), 'STL_D2_051': 462, 'STL_D2_051_Stock': 461, 'STL_D2_052': 439,
    'STL_D2_054': 473, 'STL_D2_055': 268, 'STL_D2_056': (466, 466, 465), 'STL_D2_058': 273,
    'STL_D2_059': 271, 'STL_D2_060': (493, 479, 479), 'STL_D2_062': (281, 288),
    'STL_D2_062_Stock': 277, 'STL_D2_064': 277, 'STL_D2_067': 287, 'STL_D2_068': 288,
    'STL_D2_070': 276, 'STL_D2_071': 273, 'STL_D2_071_Stock': 272, 'STL_D2_072': 264,
    'STL_D2_074': 356, 'STL_D2_075': 416, 'STL_D2_076': 424, 'STL_D2_078': 416,
    'STL_D2_078_Stock': 412, 'STL_D2_079': 435, 'STL_D2_080': 432, 'STL_D2_081': 287,
    'STL_D2_082': 433, 'STL_D2_083': 412, 'STL_D2_084': 423, 'STL_D2_084_Stock': 419,
    'SCN_D3_01': 470, 'SCN_D3_03': 527, 'SCN_D3_04': 548, 'SCN_D3_05': 470,
    'SCN_D3_07': 515, 'SCN_D3_08': 515, 'SCN_D3_09': 561, 'SCN_D3_11': 589,
    'SCN_D3_12': 619, 'SCN_D3_13': 651, 'SCN_D3_14': 675, 'STL_D3_004': 608,
    'SCN_D4_01': 654, 'SCN_D4_02': 660, 'SCN_D4_03': 665, 'SCN_D4_05': 674, 'SCN_D4_06': 687,
    'SCN_D4_07': 706, 'SCN_D4_08': 712, 'SCN_D4_09': 718, 'SCN_D4_11': 724, 'SCN_D4_16': 744,
    'SCN_D4_17': 745, 'SCN_D4_19': 747, 'SCN_D4_20': 758, 'SCN_D4_22': 759, 'SCN_D4_24': 795,
    'STL_D4_003': 799, 'STL_D4_003_Stock': 799, 'STL_D4_004': 716, 'STL_D4_004_Stock': 715,
    'STL_D4_006': 799, 'STL_D4_007': 722, 'STL_D4_009': 799, 'STL_D4_010': 725,
    'STL_D4_011': (711, 711, 718), 'STL_D4_014': 867, 'STL_D4_015': 774, 'STL_D4_017': 850,
    'STL_D4_018': 776, 'STL_D4_018_Stock': 773, 'STL_D4_021': 782, 'STL_D4_021_Stock': 780,
    'STL_D4_023': 875, 'STL_D4_024': 784, 'STL_D4_026': 893,
    'STL_D4_028': 736, 'STL_D4_029': (754, 727), 'STL_D4_030': 794, 'STL_D4_030_Stock': 790,
    'STL_D4_032': 741, 'STL_D4_033': 801, 'STL_D4_034': 740, 'STL_D4_035': 730,
    'STL_D4_037_Stock': 744, 'STL_D4_039': 797, 'STL_D4_040': 652, 'STL_D4_041': 737,
    'STL_D4_042': 799, 'STL_D4_042_Stock': 797,
    # SJ0214 fitted returns at the forecourt and new cross-stair pitches.
    'STL_D4_031': 740, 'STL_D4_037': 744, 'STL_D4_038': 788, 'STL_D4_043': 696,
    'STL_D4_044': 860, 'STL_D4_045': (771, 749, 739), 'STL_D4_046': (732, 749),
    'STL_D4_047': (953, 978), 'STL_D4_048': 812, 'STL_D4_049': (968, 1003, 990),
    'STL_D4_051': 833, 'STL_D4_052': 1059,
    'SCN_D4_23': 772, 'SCN_D4_25': 727, 'SCN_D4_26': 713, 'SCN_D4_27': 691,
    'SCN_D4_28': (880, 888, 897, 902), 'SCN_D4_29': (927, 939, 956),
    'SCN_D4_31': (731, 731, 748), 'SCN_D4_32': (940, 963, 963), 'SCN_D4_33': 1022,
    'SCN_D4_34': 790, 'SCN_D4_35': 953, 'SCN_D4_36': 1086, 'SCN_D4_37': 794,
    'SCN_D4_38': 799, 'SCN_D4_39': 861, 'SCN_D4_40': (1057, 1043, 1031),
    'STL_D5_001': 1414, 'STL_D5_003': 1408, 'STL_D5_005': 1415, 'STL_D5_005_Stock': 1409,
    'STL_D5_007': 1415, 'STL_D5_009': 1420, 'STL_D5_009_Stock': 1410, 'STL_D5_011': 1433,
    'STL_D5_011_Stock': 1425, 'STL_D5_013': (1434, 1434, 1443),
    # Headland and village shoulders, measured in ground-item order.
    'SCN_D6_01': 2400, 'SCN_D6_04': 2401, 'SCN_D6_05': 2400, 'SCN_D6_06': 2398,
    'SCN_D6_11': (2281, 2288, 2300), 'SCN_D6_13': 2402, 'SCN_D6_14': 2402,
    'SCN_D6_15': 1865, 'SCN_D6_16': 1860, 'SCN_D6_17': 1673,
    'SCN_D6_19': 2612, 'SCN_D6_20': (2595, 2607, 2619), 'SCN_D6_21': 2610,
    'SCN_D6_22': 2292, 'SCN_D6_23': 2122, 'SCN_D6_24': 2588,
    'STL_D6_014': 2402, 'STL_D6_015': 1848, 'STL_D6_016': 1660,
    'STL_D6_017': 2549, 'STL_D6_018': 2657, 'STL_D6_019': 2166, 'STL_D6_020': 2797,
    'SCN_D6_02': 2399, 'SCN_D6_03': 2398, 'SCN_D6_07': 2398, 'SCN_D6_08': 2404,
    'SCN_D6_09': (2279, 2279, 2272, 2272), 'SCN_D6_10': 2300,
    'SCN_D6_12': (2230, 2230, 2239, 2251), 'STL_D6_001': 2402,
}


PROTECTED_D1 = frozenset({'STL_D1_001', 'STL_D1_001_Stock', 'SCN_D1_01', 'SCN_D1_02'})

PROTECTED_D2 = frozenset(
    {f'STL_D2_{n:03d}' for n in range(1, 54, 4)}
    | {f'STL_D2_{n:03d}_Stock' for n in range(1, 54, 4)}
    | {'SCN_D2_04', 'SCN_D2_26'}
)

PROTECTED_D3 = frozenset(
    {f'STL_D3_{n:03d}' for n in range(1, 16, 2)}
    | {f'STL_D3_{n:03d}_Stock' for n in range(1, 16, 2)}
)

_PROTECTED_D4_NUMS = (2, 5, 8, 11, 14, 17, 20, 23, 26, 32)
PROTECTED_D4 = frozenset(
    {f'STL_D4_{n:03d}' for n in _PROTECTED_D4_NUMS}
    | {f'STL_D4_{n:03d}_Stock' for n in _PROTECTED_D4_NUMS}
    | {'SCN_D4_12', 'SCN_D4_13', 'SCN_D4_14', 'SCN_D4_15'}
)

PROTECTED_D5 = frozenset(
    {f'STL_D5_{n:03d}' for n in range(1, 14, 2)}
    | {f'STL_D5_{n:03d}_Stock' for n in range(1, 14, 2)}
)

PROTECTED_D6 = frozenset(
    {f'STL_D6_{n:03d}' for n in range(2, 13, 2)}
    | {f'STL_D6_{n:03d}_Stock' for n in range(2, 13, 2)}
)

PROTECTED_ALL = (
    PROTECTED_D1 | PROTECTED_D2 | PROTECTED_D3 | PROTECTED_D4 | PROTECTED_D5 | PROTECTED_D6
)


def levels(key, count, default, override=None, *, allow_wave2_fallback=False):
    if override is not None:
        if key in PROTECTED_ALL:
            raise ValueError(f'{key}: protected route bearing cannot be overridden')
        value = override
    else:
        value = COURSES.get(key, DIRECT.get(key, default))
    if not isinstance(value, tuple):
        return (value,)*count
    if len(value)!=count:
        if allow_wave2_fallback and key not in PROTECTED_ALL and any(
            f'_D{d}_' in key for d in range(1, 7)
        ):
            return (default,)*count
        raise ValueError(f'{key}: resurvey the {count} ground bearings')
    return value


# Final visible + collision FBX foot survey against both H16 diagonals.
# (seed-local dx, dy, absolute bearing), except back stock in world cm.
# Independent T-TOOL-34 checks the entire rim, including shallow bevels.
PITCH_SURVEY = {
    'SCN_D3_22_Item_5': (0, 0, 651.1092),
    'SCN_D4_38_Item_0': (0, 0, 798.25),
    'SCN_D4_38_Item_4': (0, 0, 798.25),
    'SCN_D4_40_Item_1': (-42, -60, 1043.0),
    'SCN_D4_40_Item_5': (-27, 0, 1031.0),
    'SCN_D4_41_Item_0': (-9, 6, 1103.3167),
    'SCN_D4_41_Item_1': (-3, -2, 1102.7076),
    'SCN_D4_41_Item_5': (0, 0, 1102.0352),
    'SCN_D6_11_Item_1': (12, -6, 2288.932),
    'SCN_D6_12_Item_2': (0, 0, 2239.1381),
    'SCN_D6_12_Item_3': (0, 0, 2251.4234),
    'SCN_D6_16_Item_8': (2, -5, COURSES['SCN_D6_16']),
    'STL_D1_020_Item_0': (0, 0, 217.5048),
    'STL_D3_010_Stock_Item_0': (0, 48, 607.625),
    'STL_D3_020_Stock_Item_0': (-30, -24, 609.1875),
    'STL_D3_021_Item_0': (34, 0, 607.625),
    'STL_D3_021_Item_5': (25, 0, 607.625),
    'STL_D3_022_Stock_Item_0': (-66, -24, 641.2083),
    'STL_D3_023_Stock_Item_0': (0, 0, 648),
    'STL_D3_024_Stock_Item_0': (0, 0, 716.1471),
    'STL_D3_025_Stock_Item_0': (15, 0, 742.8298),
    'STL_D4_003_Stock_Item_0': (0, 0, 798.2344),
    'STL_D4_027_Stock_Item_0': (0, 60, 797.4688),
    'STL_D3_031_Stock_Item_0': (-16, -12, 649.406),
    'STL_D4_029_Stock_Item_0': (-7, 0, 764.3934),
    'STL_D4_051_Item_0': (-30, -27, 833.9818),
    'STL_D4_051_Item_1': (-15, 0, 833.0),
    'STL_D6_015_Stock_Item_0': (0, 27, 1848.4144),
}


def seat_pitch(row, catalog):
    """Apply the final foot survey once, after fitting the shop-side stock."""
    import shuangjin_common as sj
    for group, field in (('items', 'offsetCm'), ('backStock', 'locationCm')):
        moves, tops = {}, {}
        for item in row.get(group, ()):
            ident, parent = item['id'], item['supportId']
            xyz = item[field]
            if parent == 'Ground':
                if ident not in PITCH_SURVEY:
                    continue
                dx, dy, z = PITCH_SURVEY[ident]
                xyz[2] = z if group == 'backStock' else z-row['centerCm'][2]
                # The stepped shrine lane has room for a low offering chest
                # and a censer, and the teahouse return takes a small parcel.
                variants = {'SCN_D6_11_Item_1': 'SM_Trade_Freight_02',
                            'SCN_D6_12_Item_2': 'SM_Trade_Ritual_20',
                            'STL_D4_029_Stock_Item_0': 'SM_Trade_Goods_20'}
                item['variant'] = variants.get(ident, item['variant'])
                if item is row['items'][0]:
                    row['workAnchorCm'][2] = z
            elif parent in moves:
                dx, dy = moves[parent]
                xyz[2] = tops[parent]
            else:
                continue
            xyz[0] += dx
            xyz[1] += dy
            moves[ident] = dx, dy
            tops[ident] = xyz[2]+catalog[item['variant']]['spanCm'][2]
    primary = row['items'][0]
    if primary['id'] in PITCH_SURVEY and 'hubId' in row:
        center = sj.transform_cm(primary['offsetCm'],row['centerCm'],row['yawDeg'])
        w,d,h = catalog[primary['variant']]['spanCm']
        yaw = row['workYawDeg']
        if row['steamSource']:
            row['steamSourceCm'] = list(sj.transform_cm((-.1*w,-.22*d,104),center,yaw))
        if h>200:
            xs,ys,_ = zip(*(sj.transform_cm((i*w/2,j*d/2,0),center,yaw)
                            for i in (-1,1) for j in (-1,1)))
            row['resolvedCanopyBoxCm'] = [min(xs),min(ys),center[2]+h-60,max(xs),max(ys),center[2]+h]
