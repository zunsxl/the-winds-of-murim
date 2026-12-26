"""DEC-167 survey pairs for the six districts, in the same plan metres as views.py.

Keep the two ends of a walk fixed across presets, hours and weather. These are
inspection stops. The stills alone cannot establish continuous passage.

RETURN_VIEWS, SHOP_VIEWS and CRAFT_VIEWS are separate studies. They stay out of the numbered
walk, so its scripts, frame counts and earlier batches keep their meaning.
"""
from __future__ import annotations

import math

from tools.shuangjin.common.frame import ue

# Existing weak approach and the reverse from its destination. The aim height
# is absolute, while the camera height is the surface before the eye offset.
_LANES = {
    "D1": ("lane-D1-packing", (105, 237, 3.04, 98.8, 254.6, 4.55)),        # ST-10
    "D2": ("lane-D2-south", (145, 318, 3.98, 149.4, 281.9, 5.4)),          # ST-12
    "D3": ("lane-D3-west", (98, 81, 8.0, 103.3, 108.3, 9.22)),             # ST-15
    "D4": ("lane-D4-back", (302, 306, 9.98, 339.8, 311.3, 14.35)),         # ST-28
    "D5": ("lane-D5-upper", (366, 58, 29.62, 384.5, 79.1, 33.11)),         # ST-30
    "D6": ("lane-D6-climb", (248, 420, 10.75, 219.0, 449.9, 15.56)),       # ST-38
}

# Dressed room ID, surveyed street approach, clear floor position, centre
# of the opening and its outward yaw. The sling shed has an open bay.
_ROOMS = {
    "D1": ("D1-02_R1", (88, 227, 2.0), (90.991, 208.040, 2.15), (89.354, 214.166), None),
    "D2": ("D2-12_R2", (131.74, 251.71, 3.738), (131.946, 241.481, 4.138), (130.112, 245.145), 81.09),
    "D3": ("D3-21_R2", (102.9, 54.34, 8.642), (105.266, 63.949, 9.042), (102.540, 60.739), -95.6),
    "D4": ("D4-24_R2", (352.03, 227.46, 14.931), (358.491, 236.590, 15.331), (355.369, 233.488), -120.65),
    "D5": ("D5-05_R2", (337.94, 125.99, 23.434), (334.760, 117.389, 24.134), (335.496, 120.534), 76.83),
    "D6": ("D6-08_R2", (187.23, 392.39, 5.99), (180.081, 400.315, 6.54), (184.114, 397.378), -43.92),
}

# Earlier registrations of cameras whose layout moved (visual-fidelity.md, controlled comparisons). Kept for the
# record, never captured. On 26 December 2026 the front of D3-21 went from three bays to two so that its door can
# swing. The opening moved 26 cm along the wall and the built counter became a free-standing one. The player's decision
# is the same: from the lane, find the seal cutter's door and see that someone works inside, and from the desk, find
# the way back out. The street stops and the room stop did not move, only their aim. The seals now lie on the desk by the
# window, so the work view turns there. The shop's inside stop moved 0.75 m to keep the new counter and the door in view.
# The packing lane was laid again in the second round, 0.6 cm lower at this stop. Its camera now stands on the measured
# ground instead of 1.1 cm above it. The decision is unchanged: which of the low sheds takes the load.
MOVED_VIEWS = {
    "lane-D1-packing": (98.8, 254.6, 3.15, 105, 237, 4.6),
    "district-D3-room-in": (102.9, 54.34, 8.642, 102.281, 60.764, 10.242),
    "district-D3-room-out": (105.266, 63.949, 9.042, 102.281, 60.764, 10.242),
    "district-D3-work": (105.266, 63.949, 9.042, 103.422, 63.791, 9.926),
    "shop-D3-21-street": (102.9, 54.34, 8.642, 102.281, 60.764, 10.242),
    "shop-D3-21-inside": (105.226, 63.434, 9.042, 103.963, 61.112, 10.172),
}

# Route bends between the fixed camera stops. The sling shed turns
# east inside the central bay, between the chest and the posts. The tea
# room turns off ST-04d below the stair cheek, then faces its porch steps.
DISTRICT_APPROACH_TURNS = {
    "D1-02_R1": ((89.128, 213.471, 2.15), (92.409, 212.405, 2.15)),
    "D4-24_R2": ((351.043, 228.043, 14.904), (352.427, 230.477, 15.031), (353.845, 230.916, 15.031)),
}

# Begin 60 cm inside the closed tea room. Turn left beyond the leaf's
# reach, follow the window aisle and round the tables by the tea chest.
DISTRICT_ROOM_TURNS = {
    "D4-24_R2": ((355.675, 234.004, 15.331), (356.037, 234.615, 15.331), (359.310, 232.676, 15.331),
                 (360.625, 234.895, 15.331), (360.063, 235.810, 15.331)),
}

# Turn in place to see the worker's task. An open door and the work surface
# can be more than a horizontal field of view apart, particularly at the loom.
_WORK = {
    "D1": (88.343, 209.857, 2.773),    # Open ledger on the freight chest
    "D2": (131.712, 244.715, 5.288),   # Balance at the tea counter
    "D3": (105.621, 61.629, 9.926),    # Seal set on the desk
    "D4": (353.586, 234.732, 16.428),  # Tea caddies on the serving counter
    "D5": (336.582, 117.386, 25.134),  # Loom, one metre above its base
    "D6": (184.795, 399.476, 7.364),   # Open watch scroll
}

# Both banks of the freight crossing are separate decisions. At the south
# crossing the existing crown view already looks back toward the landing.
_EDGES = {
    "D1": ((98, 257, 3.16), (132.3, 251.620, 3.748)),                  # ST-02 freight to tea
    "D2": ((140.052, 181, 6.429), (140.896, 132.008, 7.982)),          # ST-00c north deck
    "D3": ((141, 126, 8.0), (169.03, 101, 8.0)),                       # ST-00d customs yard
    "D4": ((300.5, 228.33, 10.942), (341, 234, 14.63)),                # ST-22a gallery to well branch
    "D5": ((323.2, 156.5, 17.328), (279, 165, 13.58)),                 # ST-03a downhill supplies
    "D6": ((183, 388, 5.6), (168.634, 344.902, 8.0)),                  # ST-58a south landing
}


# The leaves hang on the inner face of the front wall, this far inside the centre of the opening.
LEAF_HANG = .12


def _door_pose(opening, floor, yaw):
    """Stand on the porch, 1.15 m outside the inward-swinging pair, facing its centre."""
    x, y, z = ue(*opening, floor + 1.6)
    angle = math.radians(yaw)
    return (round(x + 115 * math.cos(angle), 1), round(y + 115 * math.sin(angle), 1),
            round(z, 1), round((yaw + 180) % 360, 2), 0.0)


def _toward(start, end):
    return (*start, *end[:2], round(end[2] + 1.4, 3))


DISTRICT_VIEWS = {}
DISTRICT_WORK_VIEWS = {}
DISTRICT_OPEN_DOORS = {}
DISTRICT_DOOR_IDS = {}
DISTRICT_PAIRS = {}  # Weak approach, ordinary room, working connection. Each is (out, back).

for district, (lane, reverse) in _LANES.items():
    prefix = f"district-{district}-"
    back = prefix + "return"
    DISTRICT_VIEWS[back] = reverse

    room, street, inside, opening, yaw = _ROOMS[district]
    entry, exit_view, work = prefix + "room-in", prefix + "room-out", prefix + "work"
    for name, position in ((entry, street), (exit_view, inside)):
        DISTRICT_VIEWS[name] = (*position, *opening, round(inside[2] + 1.2, 3))
    DISTRICT_WORK_VIEWS[work] = (*inside, *_WORK[district])
    if yaw is not None:
        poses = (_door_pose(opening, inside[2], yaw),)
        for name in (entry, exit_view, work):
            DISTRICT_OPEN_DOORS[name] = poses
            DISTRICT_DOOR_IDS[name] = room.split("_")[0] + "_Door_01"

    a, b = _EDGES[district]
    edge = prefix + "edge-out"
    return_edge = "SJ-01-crown" if district == "D6" else prefix + "edge-back"
    DISTRICT_VIEWS[edge] = _toward(a, b)
    if district != "D6":
        DISTRICT_VIEWS[return_edge] = _toward(b, a)
    DISTRICT_PAIRS[district] = ((lane, back), (entry, exit_view), (edge, return_edge))

# Reverse and near views the walk lacks. Each stop is a surface point on the named street.
# These lanes already have their outward view in views.py. Only the return is new.
_LANE_RETURNS = {
    "D1-freight": ("ST-54", (105, 237, 3.04), (116.4, 219.4, 3.525)),
    "D2-north": ("ST-10", (148.5, 246, 4.0), (143.7, 217.8, 4.0)),
    "D3-hill": ("ST-52", (301, 35, 18.83), (262.3, 63.2, 14.438)),
    "D4-south": ("ST-42", (319, 345, 13.5), (332.2, 376.7, 16.617)),
    "D5-garden": ("ST-22a", (341, 234, 14.63), (349.8, 202.3, 17.192)),
    "D6-shore": ("ST-49", (249, 395, 9.38), (240.5, 383.5, 8.29)),
}
# Five metres apart and aimed 8 cm above the far mark, for holes, edges and drains in the foreground.
_NEAR = {
    "D3-hill": ("ST-52", (262.3, 63.2, 14.438), (266.341, 60.255, 14.897)),
    "D4-back": ("ST-28", (339.8, 311.3, 12.943), (334.848, 310.606, 12.555)),
    "D6-shore": ("ST-49", (240.5, 383.5, 8.29), (243.472, 387.521, 8.671)),
    "D6-climb": ("ST-38", (219.0, 449.9, 14.152), (222.481, 446.311, 13.744)),
}
# Whole legs in both directions. D6-landing to D6-tower-flight is the walk from the south landing to the signal.
_LEGS = {
    "D1-quay": ("ST-06", (42, 236, 2.0), (60, 259, 2.0)),
    "D4-gallery": ("ST-43", (291, 247, 10.0), (291, 227, 10.552)),
    "D5-orchard": ("ST-04b", (367, 170, 21.6), (405, 133, 28.47)),
    "D6-landing": ("ST-05a", (183, 388, 5.6), (209, 415, 8.0)),
    "D6-west-flight": ("ST-05b", (209, 415, 8.0), (179, 431, 12.0)),
    "D6-shrine-flight": ("ST-05b", (179, 431, 12.0), (179, 451, 20.0)),
    "D6-tower-approach": ("ST-05c", (179, 451, 20.0), (165.316, 464, 20.0)),
    "D6-tower-flight": ("ST-05d", (165.316, 464, 20.0), (159, 470, 24.0)),
    "D6-forecourt": ("ST-40b", (172, 451.761, 20.0), (153, 453.826, 20.0)),
    "D6-shore-foot": ("ST-49", (232, 372, 7.2), (240.5, 383.5, 8.29)),
    "D6-shore-link": ("ST-49", (249, 395, 9.38), (248, 420, 10.75)),
    "D6-east-flight": ("ST-39", (215, 454, 14.62), (189, 486, 20.2)),
    "D6-watch-return": ("ST-39", (189, 486, 20.2), (159, 470, 24.0)),
}

RETURN_VIEWS = {}
RETURN_PAIRS = {}  # (out, back) -> street
for lane, (street, far, near) in _LANE_RETURNS.items():
    RETURN_VIEWS[lane + "-return"] = _toward(far, near)
    RETURN_PAIRS["lane-" + lane, lane + "-return"] = street
for table, suffix, lift in ((_NEAR, "-near", .08), (_LEGS, "", 1.4)):
    for leg, (street, a, b) in table.items():
        out, back = leg + suffix + "-out", leg + suffix + "-back"
        RETURN_VIEWS[out] = (*a, *b[:2], round(b[2] + lift, 3))
        RETURN_VIEWS[back] = (*b, *a[:2], round(a[2] + lift, 3))
        RETURN_PAIRS[out, back] = street

# Every room surveyed as a shop in D2 and D3: street approach, floor, centre of the front opening, its outward yaw,
# where to stand inside and what to face. The inside stop looks between the doorway and the work, clear of both open
# leaves. It keeps 0.5 m of free floor around the feet. test_district_views.py checks each row against the survey.
_SHOPS = {
    "D2-02": ((129.67, 199.5, 4.995), 5.545, (135.727, 204.247), -146.31, (139.733, 204.809), (136.959, 204.427)),
    "D2-03": ((165.635, 315.684, 4), 4.55, (160.32, 313.084), 21.318, (156.912, 313.284), (159.593, 313.762)),
    "D2-04": ((168.544, 308.23, 4), 4.55, (163.777, 305.843), 21.318, (159.684, 306.42), (161.982, 307.287)),
    "D2-05": ((171.454, 300.775, 4), 4.55, (166.785, 298.466), 21.318, (162.664, 298.993), (165.296, 298.172)),
    "D2-06": ((171.06, 301.77, 4), 4.55, (177.541, 304.111), -158.68, (180.957, 303.734), (178.368, 304.614)),
    "D2-07": ((172.51, 277.37, 4), 4.55, (177.139, 273.791), 140.36, (179.232, 270.29), (178.266, 272.87)),
    "D2-08": ((138.85, 250.59, 3.86), 4.41, (139.288, 256.569), -98.91, (140.644, 259.895), (140.853, 257.409)),
    "D2-09": ((128.28, 252.25, 3.679), 4.229, (128.98, 259.903), -98.91, (131.609, 262.307), (130.322, 259.985)),
    "D2-10": ((115.49, 254.26, 3.46), 4.01, (116.862, 259.812), -98.91, (115.145, 262.775), (115.889, 260.164)),
    "D2-11": ((142.31, 250.05, 3.92), 4.32, (141.073, 243.262), 81.09, (142.879, 239.897), (141.11, 241.988)),
    "D2-12": ((131.74, 251.71, 3.738), 4.138, (130.112, 245.145), 81.09, (131.054, 241.308), (129.985, 243.859)),
    "D2-13": ((118.95, 253.71, 3.519), 3.919, (117.405, 247.992), 81.09, (114.988, 245.744), (117.289, 247.34)),
    "D2-14": ((118.06, 292.27, 3.583), 4.133, (112.829, 291.385), 14.93, (109.558, 290.28), (112.263, 290.484)),
    "D2-15": ((122.12, 315.92, 3.515), 3.915, (123.07, 310.862), 95.19, (123.951, 307.527), (122.412, 309.632)),
    "D2-16": ((114.79, 315.25, 3.367), 3.767, (114.714, 321.468), -84.81, (112.666, 324.942), (114.307, 322.689)),
    "D2-17": ((134.53, 281.13, 3.83), 4.38, (135.219, 288.057), -104.93, (135.868, 291.345), (136.316, 288.771)),
    "D2-18": ((189.76, 275.45, 4), 4.55, (193.862, 280.099), -126.03, (195.405, 284.473), (194.458, 281.838)),
    "D2-19": ((157.34, 213.67, 4), 4.55, (156.974, 219.058), -91.3, (157.094, 223.28), (157.969, 220.821)),
    "D2-20": ((146.93, 236.95, 4), 4.4, (152.112, 236.658), 170.27, (154.463, 234.099), (152.143, 235.404)),
    "D2-21": ((145.13, 226.42, 4), 4.55, (139.635, 227.862), -9.73, (135.993, 225.824), (138.609, 226.632)),
    "D2-22": ((171.2, 244.19, 4), 4.4, (172.257, 249.452), -95.04, (170.481, 252.365), (171.323, 249.774)),
    "D2-23": ((181.86, 243.25, 4), 4.55, (181.868, 248.936), -95.04, (184.379, 252.876), (182.778, 250.581)),
    "D2-24": ((126.25, 316.3, 3.599), 3.999, (125.638, 321.65), -84.81, (123.528, 323.813), (125.844, 322.4)),
    "D3-06": ((220.81, 107.25, 9.457), 10.007, (214.079, 112.45), -35.17, (211.761, 115.663), (212.879, 113.16)),
    "D3-09": ((245.35, 142.08, 11.262), 11.662, (240.224, 146.621), -35.17, (237.298, 149.665), (238.758, 147.344)),
    "D3-16": ((66.44, 109.02, 7.026), 7.576, (72.22, 106.435), 150.26, (75.602, 106.821), (73.029, 105.911)),
    "D3-19": ((107.63, 53.88, 8.715), 9.115, (107.028, 48.517), 84.4, (106.44, 45.178), (106.921, 47.936)),
    "D3-21": ((102.9, 54.34, 8.642), 9.042, (102.54, 60.739), -95.6, (105.249, 64.186), (102.701, 63.025)),
    "D3-25": ((163.13, 40.16, 9.948), 10.348, (164.765, 45.531), -112.52, (164.779, 48.93), (163.981, 46.375)),
    "D3-26": ((238.52, 38.45, 12.631), 13.031, (243.923, 35.345), 147.09, (248.543, 33.593), (246.148, 34.972)),
    "D3-27": ((246.65, 51, 13.162), 13.562, (251.009, 47.725), 147.09, (254.676, 47.432), (251.992, 46.995)),
    "D3-29": ((248.09, 53.23, 13.257), 13.807, (242.181, 56.935), -32.91, (240.544, 60.931), (241.496, 58.3)),
    "D3-35": ((113.87, 85.81, 8), 8.4, (112.519, 91.872), -73.14, (109.953, 94.485), (112.267, 93.06)),
    "D3-38": ((166.09, 121.44, 8.234), 8.634, (165.858, 126.964), -100.3, (165.798, 130.578), (166.869, 128.25)),
    "D3-39": ((180.55, 118.81, 8.369), 8.769, (182.085, 124.794), -100.3, (180.556, 127.862), (182.279, 125.741)),
    "D3-40": ((281.76, 71.81, 16.916), 17.466, (283.94, 66.812), 101, (285.181, 63.438), (283.332, 65.061)),
    "D3-44": ((308.66, 125.04, 21.112), 21.512, (302.284, 124.431), 4.76, (299.827, 122.061), (302.166, 123.465)),
    "D3-46": ((276.03, 53.16, 15.998), 16.398, (273.447, 48.413), 53.97, (272.731, 44.252), (272.552, 46.969)),
    "D3-48": ((148.7, 119.13, 8), 8.4, (143.453, 112.358), 48.27, (140.228, 111.183), (142.227, 112.884)),
    "D3-52": ((253.24, 88.49, 12.545), 12.945, (246.973, 87.991), 9.93, (244.554, 85.309), (246.749, 86.965)),
}

SHOP_VIEWS = {}
for lot, (street, floor, opening, yaw, inside, aim) in _SHOPS.items():
    for name, view in ((f"shop-{lot}-street", (*street, *opening, round(floor + 1.2, 3))),
                       (f"shop-{lot}-inside", (*inside, floor, *aim, round(floor + 1.13, 3)))):
        SHOP_VIEWS[name] = view
        DISTRICT_OPEN_DOORS[name] = (_door_pose(opening, floor, yaw),)
        DISTRICT_DOOR_IDS[name] = lot + "_Door_01"

# Craft studies at the registered 3, 2, 1 and 0.5 m (city-life-contract.md, proof and independent acceptance).
# Mesh, a point on its surface and the unit direction from there to the camera, all in plan metres. The points and
# the clear lines come from ray casts against the staged meshes. The four stops of a study share one line of sight, so
# only the distance changes. After a rebuild of the named mesh check its row again.
CRAFT_CM = (300, 200, 100, 50)
CRAFT = {
    "D1-quay-stone": ("SM_Quay_BK11_10", (39.119, 257.489, 2.006), (0.6948, -0.1862, 0.6947)),
    "D2-shop-post": ("SM_House_D2_09", (130.227, 257.506, 5.579), (0.2588, -0.9658, -0.0175)),
    # The board above the shelf. The line before this one aimed at a leg set back under the top. Collision fills that
    # space, so the game took no picture from 1 and 0.5 m.
    "D2-shop-counter": ("SM_Counter_Shop", (131.9983, 260.4016, 4.6474), (0.1446, 0.9223, 0.3584)),
    "D2-ceramics": ("SM_Plate_Stand", (162.225, 309.381, 5.726), (0.9962, 0, 0.0872)),
    "D2-bridge-cap": ("SM_SouthArch_Deck", (166.145, 345.737, 9.639), (0.9565, -0.2563, 0.1392)),
    "D3-customs-desk": ("SM_Counter_Teller", (149.668, 74.756, 9.284), (-0.9237, 0.2475, 0.2924)),
    "D4-practice-wall": ("SM_CourtWalls", (294.6, 270.833, 11.45), (-0.3407, -0.9361, 0.0872)),
    "D4-practice-mat": ("SM_Mat_Practice", (313.715, 253.795, 10.93), (-0.6645, 0.2418, 0.7071)),
    "D4-lantern": ("SM_Lantern_Medium", (353.62, 232.67, 18.286), (-0, -0.7986, -0.6018)),
    "D5-eave": ("SM_House_D5_16", (414.531, 32.845, 38.396), (0.8496, 0.4016, 0.342)),
    "D6-shrine-step": ("SM_HarborShrine_Shell", (146.55, 446.62, 20.299), (-0.1215, -0.4535, 0.883)),
}
CRAFT_VIEWS = {}
for study, (_, target, line) in CRAFT.items():
    for distance in CRAFT_CM:
        eye = [round(p + u * distance / 100, 4) for p, u in zip(target, line)]
        CRAFT_VIEWS[f"craft-{study}-{distance}cm"] = (*eye[:2], round(eye[2] - 1.6, 4), *target)
