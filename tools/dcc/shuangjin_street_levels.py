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


# Set directly onto an existing level surface.
DIRECT = {
    'SCN_D1_03': 192, 'SCN_D1_20': 192, 'SCN_D1_22': 203, 'STL_D1_017': 210, 'STL_D1_027': 203,
    'STL_D1_035_Stock': 210,
    'STL_D2_034_Stock': 431.6, 'STL_D2_035': 360, 'STL_D2_050_Stock': 471, 'STL_D2_063': 285,
    'STL_D2_063_Stock': 285, 'STL_D2_064_Stock': 265, 'STL_D2_066': 284, 'STL_D2_066_Stock': 284,
    'STL_D2_067_Stock': 286, 'STL_D2_068_Stock': 287, 'STL_D2_072_Stock': 260,
    'STL_D2_076_Stock': 417, 'STL_D2_080_Stock': 437,
    'SCN_D3_10': 571, 'STL_D3_008': 606, 'STL_D3_012_Stock': 607, 'STL_D3_014': 606,
    'STL_D3_016_Stock': 607,
    'SCN_D4_10': 712, 'STL_D4_007_Stock': 720, 'STL_D4_012': 768, 'STL_D4_013': 724,
    'STL_D4_033_Stock': 799, 'STL_D4_036': 793, 'STL_D4_039_Stock': 793,
    'STL_D5_008': 2209,
    'SCN_D6_11': 2237,
}


# Top of the dressed stone. Adjacent items of equal height share one bed.
COURSES = {
    'SCN_D1_04': 198, 'SCN_D1_06': 224, 'SCN_D1_07': 230, 'SCN_D1_08': 225, 'SCN_D1_09': 222,
    'SCN_D1_10': 229, 'SCN_D1_12': 227, 'SCN_D1_15': (188, 188, 194), 'SCN_D1_16': 184,
    'SCN_D1_17': (216, 216, 216, 208), 'SCN_D1_18': 212, 'SCN_D1_19': 193, 'SCN_D1_21': 194,
    'STL_D1_001': 196, 'STL_D1_002': 195, 'STL_D1_002_Stock': 197, 'STL_D1_003': 183,
    'STL_D1_003_Stock': 166, 'STL_D1_004': 197, 'STL_D1_005': 188, 'STL_D1_006': 186,
    'STL_D1_008': 206, 'STL_D1_009': 198, 'STL_D1_011': 204, 'STL_D1_012': 195,
    'STL_D1_013': 197, 'STL_D1_014': 218, 'STL_D1_016_Stock': 197, 'STL_D1_018': 197,
    'STL_D1_019_Stock': 197, 'STL_D1_021': 202, 'STL_D1_022': 197, 'STL_D1_024': 204,
    'STL_D1_025': 196, 'STL_D1_025_Stock': 196, 'STL_D1_026': 216, 'STL_D1_026_Stock': 216,
    'STL_D1_028': 204, 'STL_D1_031': 198, 'STL_D1_033': 201, 'STL_D1_036': 201,
    'SCN_D2_01': 280, 'SCN_D2_02': 284, 'SCN_D2_03': 280, 'SCN_D2_05': 288, 'SCN_D2_06': 266,
    'SCN_D2_07': 264, 'SCN_D2_08': 264, 'SCN_D2_10': 295, 'SCN_D2_11': 308, 'SCN_D2_12': 310,
    'SCN_D2_13': 347, 'SCN_D2_14': 376, 'SCN_D2_15': 355, 'SCN_D2_16': (366, 354, 354, 354),
    'SCN_D2_17': (472, 472, 472, 465), 'SCN_D2_18': (481, 481, 481, 481, 493), 'SCN_D2_19': 263,
    'SCN_D2_20': 322, 'SCN_D2_21': 287, 'SCN_D2_22': 312, 'SCN_D2_23': 315, 'SCN_D2_24': 334,
    'SCN_D2_27': (396, 410, 410), 'SCN_D2_28': 362, 'SCN_D2_29': 439, 'SCN_D2_30': 433,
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
    'SCN_D3_01': 470, 'SCN_D3_02': 482, 'SCN_D3_03': 527, 'SCN_D3_04': 548, 'SCN_D3_05': 470,
    'SCN_D3_06': 492, 'SCN_D3_07': 515, 'SCN_D3_08': 515, 'SCN_D3_09': 561, 'SCN_D3_11': 589,
    'SCN_D3_12': 619, 'SCN_D3_13': 651, 'SCN_D3_14': 675, 'STL_D3_004': 608,
    'SCN_D4_01': 654, 'SCN_D4_02': 660, 'SCN_D4_03': 662, 'SCN_D4_05': 674, 'SCN_D4_06': 687,
    'SCN_D4_07': 706, 'SCN_D4_08': 712, 'SCN_D4_09': 718, 'SCN_D4_11': 724, 'SCN_D4_16': 744,
    'SCN_D4_17': 745, 'SCN_D4_19': 747, 'SCN_D4_20': 758, 'SCN_D4_22': 759, 'SCN_D4_24': 795,
    'STL_D4_003': 764, 'STL_D4_003_Stock': 764, 'STL_D4_004': 716, 'STL_D4_004_Stock': 715,
    'STL_D4_006': 769, 'STL_D4_007': 722, 'STL_D4_009': 772, 'STL_D4_010': 725,
    'STL_D4_011': (711, 711, 718), 'STL_D4_014': 867, 'STL_D4_015': 774, 'STL_D4_017': 850,
    'STL_D4_018': 776, 'STL_D4_018_Stock': 773, 'STL_D4_021': 782, 'STL_D4_021_Stock': 780,
    'STL_D4_023': 875, 'STL_D4_024': 784, 'STL_D4_026': 893, 'STL_D4_027_Stock': 799,
    'STL_D4_028': 736, 'STL_D4_029': (739, 712), 'STL_D4_030': 794, 'STL_D4_030_Stock': 790,
    'STL_D4_032': 741, 'STL_D4_033': 801, 'STL_D4_034': 740, 'STL_D4_035': 730,
    'STL_D4_037_Stock': 741, 'STL_D4_039': 797, 'STL_D4_040': 652, 'STL_D4_041': 737,
    'STL_D4_042': 799, 'STL_D4_042_Stock': 797,
    'SCN_D5_02': 1308, 'SCN_D5_04': 1310, 'SCN_D5_05': (1662, 1662, 1675), 'SCN_D5_06': 1651,
    'SCN_D5_09': 1633, 'SCN_D5_10': (1636, 1628, 1642, 1650), 'SCN_D5_11': (1851, 1851, 1852),
    'SCN_D5_12': (1788, 1774, 1764), 'SCN_D5_13': 1817, 'SCN_D5_14': (1768, 1768, 1782, 1782),
    'SCN_D5_16': (1852, 1852, 1852, 1859), 'SCN_D5_17': (2068, 2084, 2084, 2084),
    'SCN_D5_18': 1763, 'SCN_D5_19': (1852, 1842, 1829, 1829), 'SCN_D5_20': (1842, 1834, 1824),
    'SCN_D5_21': (1861, 1854, 1854), 'SCN_D5_22': (1823, 1823, 1830, 1849),
    'SCN_D5_23': (1819, 1819, 1819, 1812), 'SCN_D5_24': (1902, 1888, 1888, 1880),
    'STL_D5_001': 1414, 'STL_D5_002': (1928, 1905), 'STL_D5_003': 1408, 'STL_D5_004': 1886,
    'STL_D5_005': 1415, 'STL_D5_005_Stock': 1409, 'STL_D5_006': 1900,
    'STL_D5_007': 1415, 'STL_D5_009': 1420, 'STL_D5_009_Stock': 1410, 'STL_D5_010': 2211,
    'STL_D5_011': 1433, 'STL_D5_011_Stock': 1425, 'STL_D5_012': (2183, 2166, 2175),
    'STL_D5_013': (1434, 1434, 1443), 'STL_D5_014': 2211,
    'SCN_D6_02': 2399, 'SCN_D6_03': 2398, 'SCN_D6_07': 2398, 'SCN_D6_08': 2404,
    'SCN_D6_09': (2279, 2279, 2269, 2269), 'SCN_D6_10': 2259,
    'SCN_D6_12': (2230, 2230, 2237, 2237), 'STL_D6_001': 2402,
}


PROTECTED_D2 = frozenset(
    {f'STL_D2_{n:03d}' for n in range(1, 54, 4)}
    | {f'STL_D2_{n:03d}_Stock' for n in range(1, 54, 4)}
    | {'SCN_D2_04', 'SCN_D2_26'}
)

PROTECTED_D5 = frozenset(
    {f'STL_D5_{n:03d}' for n in range(1, 14, 2)}
    | {f'STL_D5_{n:03d}_Stock' for n in range(1, 14, 2)}
)


def levels(key, count, default, override=None, *, allow_wave2_fallback=False):
    if override is not None:
        if key in PROTECTED_D2:
            raise ValueError(f'{key}: protected D2 bearing cannot be overridden')
        if key in PROTECTED_D5:
            raise ValueError(f'{key}: protected D5 bearing cannot be overridden')
        value = override
    else:
        value = COURSES.get(key, DIRECT.get(key, default))
    if not isinstance(value, tuple):
        return (value,)*count
    if len(value)!=count:
        if allow_wave2_fallback and (
            (key not in PROTECTED_D2 and ('_D2_' in key))
            or (key not in PROTECTED_D5 and ('_D5_' in key))
        ):
            return (default,)*count
        raise ValueError(f'{key}: resurvey the {count} ground bearings')
    return value
